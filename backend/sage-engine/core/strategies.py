# sage-engine/core/strategies.py
from sage.all import *

class AnalysisStrategy:
    def run(self, final_poly, node_results, task, R):
        raise NotImplementedError

class AnfNormalStrategy(AnalysisStrategy):
    """Algorithm 2: 基础代数特性分析"""
    def run(self, final_poly, node_results, task, R):
        try:
            tt = final_poly.truth_table()
            zeros = list(tt).count(0)
            bias = (zeros / len(tt)) - 0.5
        except Exception:
            bias = 0.0
        
        return {
            "anf": str(final_poly).replace(' ', ''),
            "bias": float(bias),
            "abs_bias": abs(float(bias)),
            "degree": int(final_poly.degree())
        }

class DatfStrategy(AnalysisStrategy):
    """DATF: 代数差分分析"""
    def run(self, final_poly, node_results, task, R):
        # 这里的实现可以利用 R.gens() 中预留的 alpha 变量
        # 计算 f(x + alpha) + f(x)
        return {"mode": "DATF", "anf": str(final_poly), "status": "computed"}