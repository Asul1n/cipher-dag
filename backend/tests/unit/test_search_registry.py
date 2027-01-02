"""SearchRegistry 搜索模式注册中心测试。"""
from cipher_dag.services.solvers.search_registry import SearchRegistry, SearchContext


def _solver_stub():
    class S:
        def _call_stp(self, cvc):
            return "SAT", {"input1_r1": "0hex0001"}
        def _run_all_sat(self, cvc, limit, max_w=0):
            return [{"n": 1}]
        def _compute_max_weight(self, cvc):
            return 100
        def _run_optimal_search(self, cvc, max_w, step):
            return [{"w": max_w}]
        def _run_optimal_search_binary(self, cvc, max_w):
            return [{"w": max_w}]
    return S()


def _ctx(mode, **kw):
    payload = kw.pop("payload", {})
    return SearchContext(mode=mode, payload=payload, **kw)


def test_modes_registered():
    """四个内建模式已注册。"""
    for m in ("single", "all_sat", "optimal", "fixed"):
        assert SearchRegistry.is_registered(m), f"{m} 未注册"


def test_alias_best_all_auto():
    """别名 best/all/auto 解析到规范模式。"""
    assert SearchRegistry.canonical("best") == "optimal"
    assert SearchRegistry.canonical("all") == "all_sat"
    assert SearchRegistry.canonical("auto") == "all_sat"
    assert SearchRegistry.canonical("single") == "single"


def test_call_single_returns_model_list():
    """single handler 返回 [model]。"""
    ctx = _ctx("single", solver=_solver_stub(), cvc="CVC")
    assert SearchRegistry.call("single", ctx) == [{"input1_r1": "0hex0001"}]


def test_call_optimal_strategy_binary():
    """optimal 策略 binary → 走 _run_optimal_search_binary，max_w 推导=100。"""
    stub = _solver_stub()
    cfg = type("C", (), {"params": {"strategy": "binary"}})()
    ctx = _ctx("optimal", solver=stub, cvc="CVC", config=cfg)
    assert SearchRegistry.call("optimal", ctx) == [{"w": 100}]


def test_info_contains_metadata():
    """info() 含 kind / params_schema，供前端渲染。"""
    info = SearchRegistry.info()
    assert "optimal" in info
    assert info["optimal"]["kind"] == "solver"
    assert info["fixed"]["kind"] == "pipeline"
    assert "strategy" in info["optimal"]["params_schema"]


def test_unknown_mode_raises():
    """未知模式抛 KeyError。"""
    ctx = _ctx("nope")
    try:
        SearchRegistry.call("nope", ctx)
        assert False, "应抛 KeyError"
    except KeyError:
        pass
