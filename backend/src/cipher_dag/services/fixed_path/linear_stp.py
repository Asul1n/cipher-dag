"""固定路径线性特征处理器（STP 引擎）。

固定 ΓX→ΓY，枚举所有中间线性轨迹，计算总相关 Σ 2^-w，返回轨迹与总相关。
"""
import math
import time
from typing import Any, Dict, List, Tuple
from loguru import logger
from cipher_dag.services.analyzers.fixed_sides import (
    Side, dedupe_side, normalize_branch_values, resolve_fixed_sides,
)
from cipher_dag.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from cipher_dag.services.fixed_path.weight_limit import apply_weight_threshold
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError
from cipher_dag.services.exporters.extractor import parse_weight_value
from cipher_dag.services.linear_correlation import aggregate_correlation


class FixedLinearStpHandler:
    """固定路径线性特征验证（STP 引擎）。"""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.basic_params = payload.get('basicParams', {})

    def handle(self) -> Dict[str, Any]:
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        # 固定哪端由前端决定：只固定输入掩码 / 只固定输出掩码 / 两端都固定
        input_mask = self.payload.get('inputDiff')
        output_mask = self.payload.get('outputDiff')
        sides = resolve_fixed_sides(input_mask, output_mask, kind='掩码')

        solver_config = self.payload.get('solverConfig', {}) or {}
        solver_timeout = int(solver_config.get('timeout', 120))
        limit = int(solver_config.get('pathLimit', 100))
        # enumerate：枚举轨迹（原行为）；optimal：直接求该输入下的最小权重
        strategy = str(solver_config.get('fixedStrategy', 'enumerate'))
        if strategy not in ('enumerate', 'optimal'):
            raise ValueError(f"未知的 fixedStrategy: {strategy}（可选 enumerate/optimal）")
        # 权重上限（0 = 不限）。负数/非法值一律按 0 处理。
        try:
            weight_threshold = max(0, int(solver_config.get('weightThreshold', 0) or 0))
        except (TypeError, ValueError):
            weight_threshold = 0

        analyzer = StpLinearAnalyzer(self.payload)
        analyzer.set_user_constraints(self.payload.get('constraints', []) or [])
        analyzer.set_fixed_path(input_mode, input_mask, output_mask)

        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        # 概率阈值 2^-N → total_weight ≤ N（线性分析器本身没有这条上限）
        cvc_code = apply_weight_threshold(cvc_code, weight_threshold)
        logger.info(f"固定路径线性 CVC 生成完成: {len(cvc_code)} 字符")

        io_map = self._extract_io_map(analyzer)
        round_num = int(self.basic_params.get('roundNum', 1))
        branch_num = int(self.basic_params.get('branchNum', 4))

        # 规范化固定掩码供前端展示（复用 analyzer 的归一化逻辑，0x 前缀）
        width_hex = analyzer.default_width // 4
        input_masks = (
            [f"0x{v}" for v in normalize_branch_values(input_mask, width_hex, analyzer.block_size)]
            if input_mask else []
        )
        output_masks = (
            [f"0x{v}" for v in normalize_branch_values(output_mask, width_hex, analyzer.block_size)]
            if output_mask else []
        )

        solver = STPSolver(timeout=solver_timeout)
        truncated = False
        try:
            with solver.deadline_budget():
                if strategy == 'optimal':
                    # 有概率阈值时以它为权重上界；阈值内无解则返回 unsat。
                    max_w = weight_threshold or solver._compute_max_weight(cvc_code) or 128
                    trails = solver._run_optimal_search(cvc_code, max_w, 1)
                    weights_sorted = True
                elif len(sides) == 2:
                    # 输入输出都固定：阻塞枚举 + 精确总相关（原行为；顺序任意）
                    trails = solver.run_fixed_path(cvc_code, limit=limit)
                    weights_sorted = False
                else:
                    # 只固定一端：按权重升序枚举 weight <= 阈值的轨迹，去重键 = 自由端
                    trails = solver._run_all_sat(cvc_code, limit, weight_threshold,
                                                dedupe=dedupe_side(sides))
                    weights_sorted = True
                    truncated = bool(getattr(solver, 'last_all_sat_truncated', False))
        except STPTimeoutError as e:
            trails = e.partial_results
            timeout = True
            weights_sorted = False
        else:
            timeout = False

        return self._build_result(trails, round(time.time() - start, 2), timeout,
                                  io_map=io_map, round_num=round_num, branch_num=branch_num,
                                  input_masks=input_masks, output_masks=output_masks,
                                  sides=sides, strategy=strategy,
                                  weights_sorted=weights_sorted,
                                  weight_threshold=weight_threshold, truncated=truncated,
                                  width=analyzer.default_width)

    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]], round_num: int,
                      branch_num: int, input_masks: List[str], output_masks: List[str],
                      sides: Tuple[Side, ...], strategy: str = 'enumerate',
                      weights_sorted: bool = False, weight_threshold: int = 0,
                      truncated: bool = False, width: int = 16) -> Dict[str, Any]:
        # 线性相关度**带符号**：必须 Σ c_trail（trail 之间会相消）。
        # Σ|c_trail| 只是上界——实测 Speck-32 4 轮某组掩码两者差 9.1 倍，故分开报告。
        signed_corr, abs_corr, _per_trail = aggregate_correlation(trails, width)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        round_masks = []
        if trails:
            round_masks = self._build_round_masks(trails[0], round_num, branch_num)

        correlation_power2 = self._signed_power2(signed_corr)
        abs_power2 = self._signed_power2(abs_corr, force_positive=True)

        return {
            "engine": "stp",
            "domain": "linear",
            "solve_status": solve_status,
            "total_correlation": round(signed_corr, 18),
            # Σ|c_trail|：旧口径（只是上界，会高估真实相关度），保留供对照
            "abs_total_correlation": round(abs_corr, 18),
            "abs_correlation_power2": abs_power2,
            "correlation_power2": correlation_power2,
            "total_bias": correlation_power2,
            "trail_count": len(trails),
            "is_impossible": (not trails and not timeout),
            "solutions": trails,
            "round_num": round_num,
            "io_map": io_map,
            "input_masks": input_masks,
            "output_masks": output_masks,
            "round_masks": round_masks,
            "timeout": timeout,
            # 两端是否都被固定；只有一端固定时统计值仅是"已枚举轨迹之和"
            "input_fixed": Side.INPUT in sides,
            "output_fixed": Side.OUTPUT in sides,
            "strategy": strategy,
            "weights_sorted": weights_sorted,
            "weight_threshold": weight_threshold,
            "truncated": truncated,
            "returned": len(trails),
        }

    @staticmethod
    def _signed_power2(value: float, force_positive: bool = False) -> str:
        """把相关度写成 2^· 形式，带符号（线性相关度有正负，不能只报绝对值）。"""
        if value == 0 or not math.isfinite(value):
            return "0"
        if force_positive:
            return f"2^-{-math.log2(abs(value)):.2f}"
        return f"{'-' if value < 0 else '+'}2^-{-math.log2(abs(value)):.2f}"

    @staticmethod
    def _extract_io_map(analyzer: Any) -> Dict[str, List[str]]:
        """从分析器的输入输出索引提取 io_map（按 idx 升序）。"""
        inputs = [nid for nid, _ in sorted(analyzer._input_idx.items(), key=lambda kv: kv[1])]
        outputs = [nid for nid, _ in sorted(analyzer._output_idx.items(), key=lambda kv: kv[1])]
        return {"inputs": inputs, "outputs": outputs}

    @staticmethod
    def _trail_weight(model: Dict[str, str]) -> int:
        raw = model.get('total_weight')
        if raw is None:
            return 0
        try:
            return parse_weight_value(raw)
        except (ValueError, AttributeError):
            return 0

    @staticmethod
    def _build_round_masks(model: Dict[str, str], round_num: int,
                           branch_num: int) -> List[Dict[str, str]]:
        round_masks = []
        for r in range(1, round_num + 1):
            rd: Dict[str, str] = {}
            for b in range(1, branch_num + 1):
                in_var = f"input{b}_r{r}"
                out_var = f"output{b}_r{r}"
                if in_var in model:
                    rd[in_var] = model[in_var]
                if out_var in model:
                    rd[out_var] = model[out_var]
            if rd:
                round_masks.append(rd)
        return round_masks
