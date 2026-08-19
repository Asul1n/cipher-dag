# -*- coding: utf-8 -*-
import subprocess
import os
import re
import time
import tempfile
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, Tuple, List
from loguru import logger
from schemas.analysis_schema import SearchConfig, SearchMode

# 导入提取器
from services.exporters.extractor import parse_stp_counterexample, extract_total_weight, log_differential_trail, log_linear_trail, parse_weight_value


class STPTimeoutError(Exception):
    """STP 求解超时异常。

    当 STP 进程超过配置的超时时间仍无结果时抛出，携带已收集的部分结果
    （如 all-sat 枚举超时前找到的路径），供上层返回明确的超时状态。
    """

    def __init__(self, message: str = "STP 求解超时", partial_results: Optional[List] = None):
        super().__init__(message)
        self.partial_results = partial_results or []


class STPSolver:
    def __init__(self, binary_path: str = "stp", timeout: int = 120, save_results: bool = True):
        self.binary_path = binary_path
        # timeout 现在是「整体求解预算」（total deadline），不是单次 STP 调用超时。
        # 无论 all-sat 迭代多少次、optimal 试多少权重，总时长都被它约束。
        self.timeout = timeout
        self.save_results = save_results
        self._deadline: Optional[float] = None

        # 结果保存目录
        self.results_dir = Path(__file__).parent.parent.parent / "generated_cvc"
        self.results_dir.mkdir(exist_ok=True, parents=True)

        # 匹配 STP counterexample 输出：ASSERT( var := value ); 或 ASSERT( var = value );
        # 兼容 0bin, 0hex, 0x 前缀
        # 注意：STP 不同版本可能使用 = 或 :=
        self.res_pattern = re.compile(
            r"ASSERT\(\s*([A-Za-z0-9_]+)\s*[:=]?=\s*(0(?:bin|hex|x)?[0-9A-Fa-f]+)\s*\);"
        )

    def solve(self, base_cvc: str, config: SearchConfig, algorithm_name: str = "Unknown", branch_num: int = 4, round_num: int = 1, analysis_type: str = "differential") -> List[Dict[str, str]]:
        """
        利用 match-case 实现的模式分发中心

        Parameters
        ----------
        base_cvc : str
            CVC 约束代码
        config : SearchConfig
            搜索配置
        algorithm_name : str
            算法名称（用于保存文件）
        branch_num : int
            分支数（用于提取结果）
        round_num : int
            轮数（用于提取结果）
        analysis_type : str
            分析类型：'differential' 或 'linear'（用于日志输出）

        Returns
        -------
        List[Dict[str, str]]
            求解结果列表
        """
        mode = getattr(config, 'mode', None)
        params = getattr(config, 'params', {}) or {}
        # 兼容前端 camelCase 参数（maxWeight → max_weight）
        params = self._normalize_solver_params(params)

        # 设置整体求解预算：整个 solve() 从此刻起不超过 self.timeout 秒
        self._deadline = time.monotonic() + self.timeout

        try:
            return self._solve_internal(base_cvc, config, mode, params,
                                        algorithm_name, branch_num, round_num, analysis_type)
        finally:
            self._deadline = None

    def _remaining_time(self) -> float:
        """当前求解剩余时间（秒）。无 deadline 时返回配置超时。"""
        if self._deadline is None:
            return float(self.timeout)
        return self._deadline - time.monotonic()

    def _solve_internal(self, base_cvc: str, config: SearchConfig, mode, params, algorithm_name, branch_num, round_num, analysis_type):
        if mode == SearchMode.SINGLE:
            logger.info("STP 模式: 单路径验证")
            status, model = self._call_stp(base_cvc)
            results = [model] if model else []

        elif mode == SearchMode.ALL_SAT:
            limit = int(params.get('limit', 10))
            logger.info(f"STP 模式: 全路径枚举, limit={limit}")
            results = self._run_all_sat(base_cvc, limit)

        elif mode == SearchMode.OPTIMAL:
            max_w = int(params.get('max_weight', 0))
            step = int(params.get('step', 1))
            if max_w <= 0:
                # 未显式指定上界时，从 CVC 权重常量之和推导，保证不小于真实最小权重
                computed = self._compute_max_weight(base_cvc)
                # 推导失败（如 diff 的 w_val_* 动态权重，无 weight_* 常量）回退默认 128
                max_w = computed if computed > 0 else 128
                logger.info(f"未指定 max_weight，推导上界 max_w={max_w} (computed={computed})")
            logger.info(f"STP 模式: 最优权重搜索, max_w={max_w}, step={step}")
            results = self._run_optimal_search(base_cvc, max_w, step)

        else:
            logger.error(f"非法搜索模式: {mode}")
            return []

        # 保存结果并提取分析
        if self.save_results and results:
            self._save_and_analyze_results(
                results=results,
                cvc_code=base_cvc,
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                mode=mode.value,
                analysis_type=analysis_type
            )

        return results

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

            # 单次 STP 调用使用整体预算的剩余时间，保证总时长不超过 self.timeout
            remaining = self._remaining_time()
            if remaining <= 0:
                raise STPTimeoutError(f"STP 求解总超时 (>{self.timeout}s)")
            process = subprocess.run(
                [self.binary_path, tmp_path],
                capture_output=True,
                text=True,
                timeout=max(1, remaining)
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
            raise STPTimeoutError(f"STP 求解超时 (>{self.timeout}s)")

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
            try:
                status, model = self._call_stp(current_cvc)
            except STPTimeoutError as e:
                # 保留已收集的部分路径，抛给上层返回明确的超时状态
                e.partial_results = results
                logger.warning(f"All-SAT 第 {i} 次超时，已收集 {len(results)} 条路径")
                raise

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
            # status == "TIMEOUT" 时 _call_stp 已抛 STPTimeoutError，直接向上传播

        logger.info(f"最优搜索未找到解 (0..{max_w})")
        return []

    def _run_optimal_search_binary(self, cvc: str, max_w: int) -> List[Dict[str, str]]:
        """
        二分搜索最小权重：谓词 P(w) = SAT(BVLE(total_weight, w)) 单调递增。

        与线性扫描等价（分界点即最小权重），但调用次数 O(log2(max_w))。
        超时语义与 _run_optimal_search 一致：_call_stp 抛 STPTimeoutError 时向上传播。
        """
        lo, hi = 0, max_w
        best = None

        while lo < hi:
            mid = (lo + hi) // 2
            trial = self._insert_before_query(
                cvc, f"ASSERT(BVLE(total_weight, 0hex{mid:04x}));")
            status, model = self._call_stp(trial)
            if status == "SAT":
                hi = mid
                best = model
            else:
                lo = mid + 1

        trial = self._insert_before_query(
            cvc, f"ASSERT(BVLE(total_weight, 0hex{lo:04x}));")
        status, model = self._call_stp(trial)
        if status == "SAT":
            best = model

        return [best] if best is not None else []

    def run_fixed_path(self, cvc: str, limit: int = 100) -> List[Dict[str, str]]:
        """
        固定路径差分：枚举连接固定 ΔX→ΔY 的所有中间轨迹。

        与 _run_all_sat 不同：输入/输出差分已被固定约束锁定，阻断仅针对
        中间状态变量（v_*_r*）。若把输入/输出变量也阻断，会与固定约束
        直接冲突，导致第二次调用即 UNSAT。
        """
        results = []
        current_cvc = cvc
        intermediate_vars = self._extract_intermediate_vars(cvc)

        for i in range(limit):
            try:
                status, model = self._call_stp(current_cvc)
            except STPTimeoutError as e:
                e.partial_results = results
                logger.warning(f"固定路径枚举第 {i} 次超时，已收集 {len(results)} 条轨迹")
                raise

            if status != "SAT":
                logger.info(f"固定路径枚举结束于第 {i} 次: {status}")
                break

            results.append(model)
            blocking = self._build_var_blocking(model, intermediate_vars)
            if not blocking:
                logger.warning("无法构造阻断约束，枚举提前结束")
                break
            current_cvc = self._insert_before_query(current_cvc, blocking)

        return results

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
    def _extract_intermediate_vars(cvc: str) -> List[str]:
        """从 CVC 声明中提取中间状态变量名（v_*_r*），用于固定路径枚举阻断。"""
        pattern = re.compile(r"(v_[A-Za-z0-9_]+_r\d+)\s*:\s*BITVECTOR")
        return list(dict.fromkeys(pattern.findall(cvc)))

    @staticmethod
    def _compute_max_weight(cvc: str) -> int:
        """
        从 CVC 推导最优搜索的理论最大权重。

        - 常量权重：weight_x = 0x.. → 直接相加。
        - 动态权重：weight_x = BVPLUS(16, <位项...>) → 每个位项最大为 1，上界 = 位项数。
          只统计含 ':' 的切片项（如 carry_a[1:1]），排除 total_weight = BVPLUS(16, weight_a, ..)
          这类变量聚合行，避免重复计数。
        """
        total = 0
        const_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*(0(?:x|hex|bin)?[0-9A-Fa-f]+)\s*\);')
        for m in const_re.finditer(cvc):
            total += parse_weight_value(m.group(1))

        bvplus_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*BVPLUS\(\s*16\s*,\s*([^)]+)\)\s*\);')
        for m in bvplus_re.finditer(cvc):
            terms = [t.strip() for t in m.group(1).split(',')]
            total += sum(1 for t in terms if ':' in t)
        return total

    @staticmethod
    def _normalize_solver_params(params: dict) -> dict:
        """
        兼容前端 camelCase 求解参数：maxWeight → max_weight。

        前端 solverConfig 用 camelCase（maxWeight），后端求解器读 snake_case
        （max_weight）。复制一份并补充 snake_case 别名；已存在的 snake_case 键优先。
        """
        norm = dict(params)
        for k, v in list(norm.items()):
            snake = re.sub(r'(?<!^)(?=[A-Z])', '_', k).lower()
            if snake != k and snake not in norm:
                norm[snake] = v
        return norm

    @staticmethod
    def _build_input_blocking(model: Dict[str, str], input_vars: List[str]) -> str:
        """
        只阻断输入变量的当前赋值。
        CVC 中逻辑与使用 AND 关键字，而不是 &（位与）。
        """
        terms = []
        for var in input_vars:
            if var in model:
                val = model[var]
                terms.append(f"({var} = {val})")

        if not terms:
            return ""

        # STP/CVC 中逻辑与：使用 AND 关键字
        combined = " AND ".join(terms)
        return f"ASSERT(NOT({combined}));"

    @staticmethod
    def _build_var_blocking(model: Dict[str, str], vars: List[str]) -> str:
        """按给定变量列表的当前赋值构造阻断约束。"""
        terms = []
        for var in vars:
            if var in model:
                terms.append(f"({var} = {model[var]})")

        if not terms:
            return ""

        combined = " AND ".join(terms)
        return f"ASSERT(NOT({combined}));"

    @staticmethod
    def _build_full_blocking(model: Dict[str, str]) -> str:
        """
        降级方案：阻断模型中所有变量（不推荐，搜索空间会被过度限制）。
        """
        terms = [f"({k} = {v})" for k, v in model.items()]
        combined = " AND ".join(terms)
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

    # ------------------------------------------------------------------ #
    #  结果保存与分析
    # ------------------------------------------------------------------ #

    def _save_and_analyze_results(
        self,
        results: List[Dict[str, str]],
        cvc_code: str,
        algorithm_name: str,
        branch_num: int,
        round_num: int,
        mode: str,
        analysis_type: str = "differential"
    ) -> None:
        """
        保存 STP 求解结果到文件，并提取分析信息输出到日志。

        Parameters
        ----------
        results : List[Dict[str, str]]
            STP 求解结果列表（可能包含多条路径）
        cvc_code : str
            原始 CVC 约束代码
        algorithm_name : str
            算法名称（用于文件命名）
        branch_num : int
            分支数
        round_num : int
            轮数
        mode : str
            求解模式（single/all_sat/optimal）
        analysis_type : str
            分析类型：'differential' 或 'linear'
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_filename = f"{algorithm_name}_r{round_num}_{timestamp}"

        # 1. 保存 CVC 约束文件
        cvc_file = self.results_dir / f"{base_filename}.cvc"
        cvc_file.write_text(cvc_code, encoding='utf-8')
        logger.info(f"CVC 约束已保存: {cvc_file}")

        # 2. 保存 STP 输出结果（JSON 格式）
        json_file = self.results_dir / f"{base_filename}_result.json"
        result_data = {
            "algorithm": algorithm_name,
            "rounds": round_num,
            "branches": branch_num,
            "mode": mode,
            "timestamp": timestamp,
            "solution_count": len(results),
            "solutions": results
        }
        json_file.write_text(json.dumps(result_data, indent=2, ensure_ascii=False), encoding='utf-8')
        logger.info(f"求解结果已保存: {json_file}")

        # 3. 提取并输出每条路径的分析信息到日志
        for idx, solution in enumerate(results, 1):
            logger.info(f"\n{'='*60}")

            # 根据分析类型输出不同的日志
            if analysis_type == "linear":
                logger.info(f"线性特征 #{idx} (模式: {mode})")
            else:
                logger.info(f"差分路径 #{idx} (模式: {mode})")

            logger.info(f"{'='*60}")

            # 将 solution 转换为 STP 输出格式（ASSERT 格式）
            stp_output = self._format_solution_as_stp_output(solution)

            # 根据分析类型调用不同的日志函数
            if analysis_type == "linear":
                log_linear_trail(
                    source=stp_output,
                    algorithm_name=algorithm_name,
                    branch_num=branch_num,
                    round_num=round_num
                )
            else:
                log_differential_trail(
                    source=stp_output,
                    algorithm_name=algorithm_name,
                    branch_num=branch_num,
                    round_num=round_num
                )

            # 提取概率（total_weight）
            total_weight = extract_total_weight(stp_output)
            if total_weight:
                try:
                    weight_int = parse_weight_value(total_weight)
                    if analysis_type == "linear":
                        # 线性分析：权重表示相关优势
                        logger.info(f"总权重: {total_weight} (相关优势 2^{weight_int})")
                    else:
                        # 差分分析：权重表示概率
                        probability_bits = 64 - weight_int  # 假设 64 位分组密码
                        logger.info(f"总权重: {total_weight} ({weight_int} 比特)")
                        logger.info(f"差分概率: 2^{-probability_bits}")
                except (ValueError, AttributeError) as e:
                    logger.warning(f"无法解析权重值 '{total_weight}': {e}")
            else:
                logger.info("未找到权重信息")

        # 根据分析类型输出不同的总结信息
        if analysis_type == "linear":
            logger.info(f"\n共找到 {len(results)} 条线性特征")
        else:
            logger.info(f"\n共找到 {len(results)} 条差分路径")

    @staticmethod
    def _format_solution_as_stp_output(solution: Dict[str, str]) -> str:
        """
        将 solution 字典格式化为 STP counterexample 输出格式。

        Parameters
        ----------
        solution : Dict[str, str]
            STP 求解结果 {var_name: value}

        Returns
        -------
        str
            STP 输出格式字符串
        """
        lines = []
        for var_name, value in solution.items():
            # 保持原始值格式（0hex, 0bin, 0x）
            # STP counterexample 使用 := 而不是 =
            lines.append(f"ASSERT( {var_name} := {value} );")

        lines.append("Invalid.")
        return "\n".join(lines)