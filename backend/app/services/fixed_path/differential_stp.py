"""固定路径差分验证处理器（STP 引擎）。

固定 ΔX→ΔY，枚举所有中间轨迹，计算 Pr[ΔX→ΔY] = Σ 2^-w，返回轨迹与总概率。
"""
import math
import time
from typing import Any, Dict, List
from loguru import logger
from schemas.algrithm_model import CipherRequest
from services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from services.solvers.stp_solver import STPSolver, STPTimeoutError
from services.exporters.extractor import parse_weight_value


class FixedDifferentialStpHandler:
    """固定路径差分验证（STP 引擎）。"""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload
        self.basic_params = payload.get('basicParams', {})

    def handle(self) -> Dict[str, Any]:
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        input_diff = self.payload.get('inputDiff')
        # 输出差分可选：留空 → 不注入输出约束，输出自由。
        output_diff = self.payload.get('outputDiff')
        if not input_diff:
            raise ValueError(
                "固定路径差分需要提供 inputDiff（outputDiff 可选：留空则输出自由）")

        solver_config = self.payload.get('solverConfig', {}) or {}
        solver_timeout = int(solver_config.get('timeout', 120))
        limit = int(solver_config.get('pathLimit', 100))
        # enumerate：枚举轨迹（原行为）；optimal：直接求该输入下的最小权重
        strategy = str(solver_config.get('fixedStrategy', 'enumerate'))
        if strategy not in ('enumerate', 'optimal'):
            raise ValueError(f"未知的 fixedStrategy: {strategy}（可选 enumerate/optimal）")

        cipher_request = CipherRequest(**self.payload)
        analyzer = StpDiffAnalyzer(cipher_request)
        analyzer.set_user_constraints(self.payload.get('constraints', []) or [])
        analyzer.set_fixed_path(input_mode, input_diff, output_diff)

        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        logger.info(f"固定路径 CVC 生成完成: {len(cvc_code)} 字符")

        io_map = self._extract_io_map(analyzer)
        round_num = int(self.basic_params.get('roundNum', 1))

        solver = STPSolver(timeout=solver_timeout)
        try:
            if strategy == 'optimal':
                # 求该输入下的最小权重：不做枚举，扫描 0..上界，第一个 SAT 即最优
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
                                  io_map=io_map, round_num=round_num,
                                  output_fixed=bool(output_diff), strategy=strategy)

    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]],
                      round_num: int, output_fixed: bool = True,
                      strategy: str = 'enumerate') -> Dict[str, Any]:
        total_prob = 0.0
        for model in trails:
            weight = self._trail_weight(model)
            total_prob += 2.0 ** (-weight)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        return {
            "engine": "stp",
            "domain": "differential",
            "solve_status": solve_status,
            "total_probability": round(total_prob, 18),
            "probability_power2": f"2^-{-math.log2(total_prob):.2f}" if total_prob > 0 else "0",
            "trail_count": len(trails),
            "is_impossible": (not trails and not timeout),
            "solutions": trails,
            "round_num": round_num,
            "io_map": io_map,
            "timeout": timeout,
            # 输出差分是否被固定；为 False 时 total_probability 只是"已枚举轨迹的概率和"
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
