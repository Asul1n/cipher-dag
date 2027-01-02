# -*- coding: utf-8 -*-
import subprocess
import os
import re
import time
import tempfile
import json
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, Tuple, List
from loguru import logger
from cipher_dag.schemas.analysis_schema import SearchConfig
from cipher_dag.services.solvers.search_registry import SearchContext, SearchRegistry

# 导入提取器
from cipher_dag.services.exporters.extractor import parse_stp_counterexample, extract_total_weight, log_differential_trail, log_linear_trail, parse_weight_value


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

        # "所有路径"模式是否因撞上 limit 而提前停止（供前端提示用户调大上限）
        self.last_all_sat_truncated: bool = False

        # 结果保存目录（统一锚定到 GENERATED_CVC_DIR，避免写入包源码目录）
        from cipher_dag.config.config import GENERATED_CVC_DIR
        self.results_dir = GENERATED_CVC_DIR
        self.results_dir.mkdir(exist_ok=True, parents=True)

        # 匹配 STP counterexample 输出：ASSERT( var := value ); 或 ASSERT( var = value );
        # 兼容 0bin, 0hex, 0x 前缀
        # 注意：STP 不同版本可能使用 = 或 :=
        self.res_pattern = re.compile(
            r"ASSERT\(\s*([A-Za-z0-9_]+)\s*[:=]?=\s*(0(?:bin|hex|x)?[0-9A-Fa-f]+)\s*\);"
        )

    def solve(self, base_cvc: str, config: SearchConfig, algorithm_name: str = "Unknown",
              branch_num: int = 4, round_num: int = 1, analysis_type: str = "differential") -> List[Dict[str, str]]:
        """
        求解入口：deadline 管理 + 参数归一化 + 经 SearchRegistry 分派。

        各模式的 handler 在 search_registry.py 注册（single/all_sat/optimal/fixed）。
        """
        mode = getattr(config, 'mode', None)
        params = getattr(config, 'params', {}) or {}
        params = self._normalize_solver_params(params)

        # 设置整体求解预算：整个 solve() 从此刻起不超过 self.timeout 秒
        with self.deadline_budget():
            if mode is None or not SearchRegistry.is_registered(mode.value):
                logger.error(f"非法搜索模式: {mode}")
                return []

            ctx = SearchContext(
                mode=mode.value,
                payload={},
                cvc=base_cvc,
                solver=self,
                config=SearchConfig(mode=mode, params=params),
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                analysis_type=analysis_type,
            )
            results = SearchRegistry.call(mode.value, ctx)

            # 保存结果并提取分析（与旧 _solve_internal 行为一致）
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

    @contextmanager
    def deadline_budget(self, timeout: Optional[float] = None):
        """激活整体求解超时预算（供 solve() 与固定路径 handler 共用，防止绕过 _deadline）。"""
        prev = self._deadline
        budget = self.timeout if timeout is None else timeout
        self._deadline = time.monotonic() + budget
        try:
            yield
        finally:
            self._deadline = prev

    def _remaining_time(self) -> float:
        """当前求解剩余时间（秒）。无 deadline 时返回配置超时。"""
        if self._deadline is None:
            return float(self.timeout)
        return self._deadline - time.monotonic()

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

    def _run_all_sat(self, cvc: str, limit: int, max_w: int = 0,
                     dedupe: str = 'input') -> List[Dict[str, str]]:
        """
        按权重升序枚举特征（"所有路径"模式），**两趟**：

        - **第一趟（多样性优先）**：逐权重注入 `total_weight = w`，但只阻断 `dedupe`
          指定的那一端的变量，阻断集跨权重档累积 → 该端每个取值只出一条代表。
          `dedupe='input'` 阻断 `input{b}_r1`（自动搜索、只固定输出都用它）；
          `dedupe='output'` 阻断最后一轮的 `output{b}_rN`（只固定输入时用它——
          此时输入被固定，阻断输出才是"探索输出差分分布"）。
        - **第二趟（补齐内部变体）**：仅当第一趟没填满 limit 时执行，改用**全变量阻断**
          枚举剩余特征，跳过第一趟已返回的赋值。

        于是默认（小 limit）拿到的是"去重端互不相同"的一批；提高 limit 后可拿到
        全部特征。全程按权重升序，故最优解一定在最前；超时时已收集的即 best-so-far。

        `last_all_sat_truncated` 标记是否因撞 limit 而提前停止（前端据此提示调大上限）。
        无 `total_weight` 声明的模型无法按权重分层，退化为单趟（只跑第一趟）。
        """
        declared = "total_weight : BITVECTOR" in cvc
        if declared and max_w <= 0:
            computed = self._compute_max_weight(cvc)
            max_w = computed if computed > 0 else 128

        self.last_all_sat_truncated = False
        results: List[Dict[str, str]] = []
        levels = list(range(0, max_w + 1)) if declared else [None]
        dedupe_vars = (self._extract_final_output_vars(cvc) if dedupe == 'output'
                       else self._extract_round1_input_vars(cvc))

        def base_cvc(w: Optional[int]) -> str:
            if w is None:
                return cvc
            return self._insert_before_query(cvc, f"ASSERT(total_weight = 0hex{w:04x});")

        # ---- 第一趟：多样性优先（只阻断去重端的变量，阻断集跨档累积）----
        dedupe_block = ""  # 累积的阻断语句文本，一次插入，避免 O(n²) 字符串拷贝
        for w in levels:
            if len(results) >= limit:
                break
            while len(results) < limit:
                current = base_cvc(w)
                if dedupe_block:
                    current = self._insert_before_query(current, dedupe_block)
                status, model = self._all_sat_call(current, w, results)
                if status != "SAT":
                    break
                results.append(model)
                if dedupe_vars:
                    dedupe_block += self._build_dedupe_blocking(model, dedupe_vars) + "\n"
            if not dedupe_vars:
                break  # 无去重变量，第一趟即全部

        if len(results) >= limit:
            self.last_all_sat_truncated = True
            logger.info(f"All-SAT 第一趟即达上限 {limit}，标记 truncated")
            return results

        # ---- 第二趟：全变量阻断，补齐同一去重端的内部变体 ----
        seen = {self._assignment_key(m) for m in results}
        for w in levels:
            if len(results) >= limit:
                break
            current = base_cvc(w)
            while len(results) < limit:
                status, model = self._all_sat_call(current, w, results)
                if status != "SAT":
                    break
                key = self._assignment_key(model)
                if key not in seen:
                    seen.add(key)
                    results.append(model)
                current = self._insert_before_query(
                    current, self._build_full_blocking(model))

        self.last_all_sat_truncated = len(results) >= limit
        return results

    def _all_sat_call(self, cvc: str, w: Optional[int], results: List[Dict[str, str]]):
        """包一层超时语义：把已收集结果挂到异常上再抛，供上层返回 best-so-far。"""
        try:
            return self._call_stp(cvc)
        except STPTimeoutError as e:
            e.partial_results = results
            logger.warning(
                f"All-SAT(升序) 权重 w={w} 超时，已收集 {len(results)} 条路径")
            raise

    @staticmethod
    def _extract_round1_input_vars(cvc: str) -> List[str]:
        """第一轮输入变量（input{b}_r1）—— 即"输入差分"本身，用于去重阻断。"""
        return sorted(set(re.findall(r"\b(input\d+_r1)\b", cvc)))

    @staticmethod
    def _extract_final_output_vars(cvc: str) -> List[str]:
        """最后一轮输出变量（output{b}_rN）—— 即"输出差分/掩码"本身，用于自由端去重阻断。

        轮次按**数值**取最大（避免 r10 被字符串比较当成最小）。实测差分与线性的 CVC
        都声明了 output{b}_r{k}，故不需要回退分支。
        """
        found = re.findall(r"\b(output\d+_r(\d+))\b", cvc)
        if not found:
            return []
        last_round = max(int(r) for _, r in found)
        return sorted({var for var, r in found if int(r) == last_round})

    @staticmethod
    def _build_dedupe_blocking(model: Dict[str, str], dedupe_vars: List[str]) -> str:
        """阻断某个"去重端"取值组合（不阻断其它变量，故其它变体仍可枚举到）。"""
        terms = [f"({v} = {model[v]})" for v in dedupe_vars if v in model]
        if not terms:
            return ""
        return f"ASSERT(NOT({' AND '.join(terms)}));"

    @staticmethod
    def _assignment_key(model: Dict[str, str]) -> tuple:
        """完整赋值的可哈希键，用于第二趟跳过第一趟已返回的那条。"""
        return tuple(sorted(model.items()))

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
        固定路径差分：枚举连接固定 ΔX→ΔY 的所有中间轨迹（**两端都被固定**时才走这条
        路径；只固定一端时由 handler 改用 `_run_all_sat` 按自由端去重枚举）。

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

        权重变量名两套：线性路径用 `weight_*`，差分路径用 `w_val_*`
        （见 stp_diff/nonlinear.py:138-139）。两者都要识别，否则差分恒得 0。
        """
        total = 0
        weight_var = r'(?:weight_|w_val_)\w+'
        const_re = re.compile(
            rf'ASSERT\(\s*{weight_var}\s*=\s*(0(?:x|hex|bin)?[0-9A-Fa-f]+)\s*\);')
        for m in const_re.finditer(cvc):
            total += parse_weight_value(m.group(1))

        bvplus_re = re.compile(
            rf'ASSERT\(\s*{weight_var}\s*=\s*BVPLUS\(\s*16\s*,\s*([^)]+)\)\s*\);')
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
                        # 差分分析：总权重 w 即概率指数，Pr = 2^-w
                        # （此前误用 64 - w，把权重 5 打印成 2^-59）
                        logger.info(f"总权重: {total_weight} ({weight_int} 比特)")
                        logger.info(f"差分概率: 2^-{weight_int}")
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