"""固定路径线性特征处理器（STP 引擎）。

固定 ΓX→ΓY，枚举所有中间线性轨迹，计算总相关 Σ 2^-w，返回轨迹与总相关。
"""
import math
import time
from typing import Any, Dict, List
from loguru import logger
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from services.solvers.stp_solver import STPSolver, STPTimeoutError
from services.exporters.extractor import parse_weight_value


class FixedLinearStpHandler:
    """固定路径线性特征验证（STP 引擎）。"""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.basic_params = payload.get('basicParams', {})

    def handle(self) -> Dict[str, Any]:
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        input_mask = self.payload.get('inputDiff')
        # 输出掩码可选：留空 → 不注入输出约束，输出自由（与差分侧一致）
        output_mask = self.payload.get('outputDiff')
        if not input_mask:
            raise ValueError(
                "固定路径线性分析需要提供 inputDiff（outputDiff 可选：留空则输出自由）")

        solver_config = self.payload.get('solverConfig', {}) or {}
        solver_timeout = int(solver_config.get('timeout', 120))
        limit = int(solver_config.get('pathLimit', 100))
        # enumerate：枚举轨迹（原行为）；optimal：直接求该输入下的最小权重
        strategy = str(solver_config.get('fixedStrategy', 'enumerate'))
        if strategy not in ('enumerate', 'optimal'):
            raise ValueError(f"未知的 fixedStrategy: {strategy}（可选 enumerate/optimal）")

        analyzer = StpLinearAnalyzer(self.payload)
        analyzer.set_user_constraints(self.payload.get('constraints', []) or [])
        analyzer.set_fixed_path(input_mode, input_mask, output_mask)

        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        logger.info(f"固定路径线性 CVC 生成完成: {len(cvc_code)} 字符")

        io_map = self._extract_io_map(analyzer)
        round_num = int(self.basic_params.get('roundNum', 1))
        branch_num = int(self.basic_params.get('branchNum', 4))

        # 规范化固定掩码供前端展示（复用 analyzer 的归一化逻辑，0x 前缀）
        width_hex = analyzer.default_width // 4
        input_masks = [f"0x{v}" for v in analyzer._normalize_branch_mask(input_mask, width_hex)]
        output_masks = (
            [f"0x{v}" for v in analyzer._normalize_branch_mask(output_mask, width_hex)]
            if output_mask else []
        )

        solver = STPSolver(timeout=solver_timeout)
        try:
            if strategy == 'optimal':
                max_w = solver._compute_max_weight(cvc_code) or 128
                trails = solver._run_optimal_search(cvc_code, max_w, 1)
            else:
                trails = solver.run_fixed_path(cvc_code, limit=limit)
        except STPTimeoutError as e:
            trails = e.partial_results
            timeout = True
        else:
            timeout = False

        return self._build_result(trails, round(time.time() - start, 2), timeout,
                                  io_map=io_map, round_num=round_num, branch_num=branch_num,
                                  input_masks=input_masks, output_masks=output_masks,
                                  output_fixed=bool(output_mask), strategy=strategy)

    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]], round_num: int,
                      branch_num: int, input_masks: List[str], output_masks: List[str],
                      output_fixed: bool = True, strategy: str = 'enumerate') -> Dict[str, Any]:
        total_corr = 0.0
        for model in trails:
            weight = self._trail_weight(model)
            total_corr += 2.0 ** (-weight)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        round_masks = []
        if trails:
            round_masks = self._build_round_masks(trails[0], round_num, branch_num)

        correlation_power2 = f"2^-{-math.log2(total_corr):.2f}" if total_corr > 0 else "0"

        return {
            "engine": "stp",
            "domain": "linear",
            "solve_status": solve_status,
            "total_correlation": round(total_corr, 18),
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
            # 输出掩码是否被固定；false 时 total_correlation 只是"已枚举轨迹的相关和"
            "output_fixed": output_fixed,
            "strategy": strategy,
        }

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
