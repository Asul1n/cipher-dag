import subprocess
import os
import re
import tempfile
from typing import Dict, Optional, Tuple, List
from loguru import logger
from schemas.analysis_schema import SearchConfig, SearchMode

class STPSolver:
    def __init__(self, binary_path: str = "stp", timeout: int = 60):
        self.binary_path = binary_path
        self.timeout = timeout

        # 匹配 STP counterexample 输出：ASSERT( var := 0bin0101... );
        # 兼容 0bin, 0hex, 0x 前缀
        self.res_pattern = re.compile(
            r"ASSERT\(\s*([A-Za-z0-9_]+)\s*:=\s*(0(?:bin|hex|x)?[0-9A-Fa-f]+)\s*\);"
        )

    def solve(self, base_cvc: str, config: SearchConfig) -> List[Dict[str, str]]:
        """
        利用 match-case 实现的模式分发中心
        """
        mode = getattr(config, 'mode', None)
        params = getattr(config, 'params', {}) or {}

        if mode == SearchMode.SINGLE:
            logger.info("STP 模式: 单路径验证")
            status, model = self._call_stp(base_cvc)
            return [model] if model else []

        elif mode == SearchMode.ALL_SAT:
            limit = int(params.get('limit', 10))
            logger.info(f"STP 模式: 全路径枚举, limit={limit}")
            return self._run_all_sat(base_cvc, limit)

        elif mode == SearchMode.OPTIMAL:
            max_w = int(params.get('max_weight', 128))
            step = int(params.get('step', 1))
            logger.info(f"STP 模式: 最优权重搜索, max_w={max_w}, step={step}")
            return self._run_optimal_search(base_cvc, max_w, step)

        else:
            logger.error(f"非法搜索模式: {mode}")
            return []

    # ------------------------------------------------------------------ #
    #  原子调用
    # ------------------------------------------------------------------ #

    def _call_stp(self, cvc_content: str) -> Tuple[str, Optional[Dict[str, str]]]:
        """
        调用 STP 进程。
        @return: ("SAT"|"UNSAT"|"ERROR", model_dict|None)
        """
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".cvc", mode="w", delete=False, encoding="utf-8"
            ) as tmp:
                tmp.write(cvc_content)
                tmp_path = tmp.name

            process = subprocess.run(
                [self.binary_path, tmp_path],
                capture_output=True,
                text=True,
                timeout=self.timeout
            )

            stdout = process.stdout
            stderr = process.stderr

            if "Invalid." in stdout:
                model = {var: val for var, val in self.res_pattern.findall(stdout)}
                logger.info(f"STP SAT, 提取 {len(model)} 个变量")
                return "SAT", model

            if "Valid." in stdout:
                return "UNSAT", None

            # STP 返回了其他内容（如语法错误）
            logger.error(f"STP 异常输出:\nstdout={stdout[:500]}\nstderr={stderr[:500]}")
            return "ERROR", None

        except subprocess.TimeoutExpired:
            logger.error(f"STP 超时 (>{self.timeout}s)")
            return "TIMEOUT", None

        except FileNotFoundError:
            logger.error(f"STP 二进制未找到: {self.binary_path}")
            return "ERROR", None

        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    # ------------------------------------------------------------------ #
    #  策略层
    # ------------------------------------------------------------------ #

    def _run_all_sat(self, cvc: str, limit: int) -> List[Dict[str, str]]:
        """
        枚举多条差分路径。
        
        🔴 关键修复：只阻断输入变量（input.*_r1），而非所有含 _r 的变量。
        密码分析中，我们只关心不同的输入差分，中间变量赋值随输入确定。
        """
        results = []
        current_cvc = cvc
        
        # 预提取输入变量名（用于阻断），避免每次正则
        input_vars = self._extract_input_vars(cvc)

        for i in range(limit):
            status, model = self._call_stp(current_cvc)
            
            if status != "SAT":
                logger.info(f"All-SAT 结束于第 {i} 次: {status}")
                break

            results.append(model)

            # 构建阻断约束：排除当前输入差分组合
            # 格式：ASSERT(NOT((input1_r1 = 0bin...) & (input2_r1 = 0bin...)));
            if not input_vars:
                # 没有识别到输入变量，阻断整个模型（降级方案）
                blocking = self._build_full_blocking(model)
            else:
                blocking = self._build_input_blocking(model, input_vars)

            # 🔴 关键修复：在 QUERY(FALSE); 之前插入阻断，而不是 str.replace
            current_cvc = self._insert_before_query(current_cvc, blocking)

        return results

    def _run_optimal_search(self, cvc: str, max_w: int, step: int) -> List[Dict[str, str]]:
        """
        最优权重搜索：从 0 开始逐步增加权重，第一个 SAT 即最小权重解。
        
        🔴 关键修复：0hex 必须补齐 4 位（16-bit），之前 0hex{w:02x} 只有 2 位。
        """
        for w in range(0, max_w + 1, step):
            # BITVECTOR(16) 的 16 进制常量必须是 4 位：0hex0080
            w_const = f"0hex{w:04x}"
            extra = f"ASSERT(total_weight = {w_const});"
            
            trial_cvc = self._insert_before_query(cvc, extra)
            status, model = self._call_stp(trial_cvc)
            
            if status == "SAT":
                logger.info(f"最优权重找到: w={w}")
                return [model]
            
            if status == "TIMEOUT":
                logger.warning(f"权重 w={w} 时 STP 超时")
                return []

        logger.info(f"最优搜索未找到解 (0..{max_w})")
        return []

    # ------------------------------------------------------------------ #
    #  辅助方法
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_input_vars(cvc: str) -> List[str]:
        """
        从 CVC 声明中提取输入变量名（如 input1_r1, input2_r1）。
        用于 all-sat 时只阻断输入差分。
        """
        # 匹配 "input1_r1 : BITVECTOR(32);" 这样的声明
        pattern = re.compile(r"(input\d+_r\d+)\s*:\s*BITVECTOR")
        return list(dict.fromkeys(pattern.findall(cvc)))  # 去重保序

    @staticmethod
    def _build_input_blocking(model: Dict[str, str], input_vars: List[str]) -> str:
        """
        只阻断输入变量的当前赋值。
        CVC 中逻辑与用 &（位与）或 AND（布尔），这里用 & 连接等式。
        """
        terms = []
        for var in input_vars:
            if var in model:
                val = model[var]
                terms.append(f"({var} = {val})")
        
        if not terms:
            return ""
        
        # STP 中多条件与：用 & 连接
        combined = " & ".join(terms)
        return f"ASSERT(NOT({combined}));"

    @staticmethod
    def _build_full_blocking(model: Dict[str, str]) -> str:
        """
        降级方案：阻断模型中所有变量（不推荐，搜索空间会被过度限制）。
        """
        terms = [f"({k} = {v})" for k, v in model.items()]
        combined = " & ".join(terms)
        return f"ASSERT(NOT({combined}));"

    @staticmethod
    def _insert_before_query(cvc: str, stmt: str) -> str:
        """
        在最后一个 QUERY(FALSE); 之前插入新约束。
        避免 str.replace 因空格差异而失效。
        """
        # 找到最后一个 QUERY 的位置
        query_idx = cvc.rfind("QUERY(FALSE);")
        if query_idx == -1:
            # 如果没有 QUERY，直接追加
            return cvc + "\n" + stmt + "\nQUERY(FALSE);\nCOUNTEREXAMPLE;"
        
        return cvc[:query_idx] + stmt + "\n" + cvc[query_idx:]