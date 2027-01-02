# backend/tests/test_all_sat_dedupe_side.py
"""去重键 = 自由端：`_run_all_sat(dedupe=...)` 的变量提取。

（`dedupe='input'` 是默认值，自动搜索模式依赖它——见 test_all_sat_diversity.py。）
"""
from cipher_dag.services.solvers.stp_solver import STPSolver

CVC = """
input1_r1 : BITVECTOR(16);
input2_r1 : BITVECTOR(16);
output1_r1 : BITVECTOR(16);
output2_r1 : BITVECTOR(16);
output1_r3 : BITVECTOR(16);
output2_r3 : BITVECTOR(16);
ASSERT(input1_r1 = output1_r1);
QUERY(FALSE);
"""


def test_extract_final_output_vars_takes_last_round_only():
    """只取最后一轮的输出变量（中间轮的 output*_r1 不算"输出差分"）。"""
    assert STPSolver._extract_final_output_vars(CVC) == ['output1_r3', 'output2_r3']


def test_extract_final_output_vars_handles_two_digit_rounds():
    """轮次按**数值**取最大，不是按字符串比较（r10 > r9）。"""
    cvc = "output1_r9 : BITVECTOR(16);\noutput1_r10 : BITVECTOR(16);\nQUERY(FALSE);\n"
    assert STPSolver._extract_final_output_vars(cvc) == ['output1_r10']


def test_extract_final_output_vars_empty_when_absent():
    assert STPSolver._extract_final_output_vars("input1_r1 : BITVECTOR(16);\nQUERY(FALSE);") == []
