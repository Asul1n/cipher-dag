"""CVC 权重上限注入工具测试。"""
from cipher_dag.services.fixed_path.weight_limit import apply_weight_threshold


CVC = """total_weight : BITVECTOR(16);
ASSERT(BVLE(total_weight, 0bin0000000010000000));
QUERY(FALSE);
COUNTEREXAMPLE;
"""


def test_zero_threshold_is_noop():
    assert apply_weight_threshold(CVC, 0) == CVC
    assert apply_weight_threshold(CVC, -3) == CVC


def test_inserts_bvle_before_last_query():
    out = apply_weight_threshold(CVC, 10)
    assert "ASSERT(BVLE(total_weight, 0hex000a));" in out
    assert out.count("QUERY(FALSE);") == 1
    assert out.index("ASSERT(BVLE(total_weight, 0hex000a));") < out.index("QUERY(FALSE);")


def test_missing_total_weight_is_noop():
    cvc = "QUERY(FALSE);\nCOUNTEREXAMPLE;\n"
    assert apply_weight_threshold(cvc, 10) == cvc


def test_no_query_appends_constraint_and_query():
    out = apply_weight_threshold("total_weight : BITVECTOR(16);\n", 7)
    assert "ASSERT(BVLE(total_weight, 0hex0007));" in out
    assert out.rstrip().endswith("COUNTEREXAMPLE;")
