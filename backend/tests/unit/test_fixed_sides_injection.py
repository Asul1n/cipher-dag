# backend/tests/unit/test_fixed_sides_injection.py
"""固定端注入：差分与线性**共用一份实现**，注入结果必须逐字相同。

（两个分析器在本测试的脚手架下产出完全相同的断言列表——实测确认；
故本文件既是新增的"只固定输出"注入测试，也是"实现只有一份"的钉子。）
"""
import pytest

from cipher_dag.services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from cipher_dag.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def _analyzer(cls, branch_num=2, round_num=2, block_size=64):
    """空图 + 手工注入输入/输出索引（沿用 test_fixed_path_analyzer.py 的做法）。"""
    payload = {
        'basicParams': {
            'algorithmName': 'TEST',
            'roundNum': round_num,
            'blockSize': block_size,
            'branchNum': branch_num,
            'roundFunction': 'F',
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'mode': 'fixed',
        'isLastRoundDifferent': False,
    }
    a = cls(payload)
    a._input_idx = {f'in{i}': i for i in range(1, branch_num + 1)}
    a._output_idx = {f'out{i}': i for i in range(1, branch_num + 1)}
    a._node_meta = {}
    for i in range(1, branch_num + 1):
        a._node_meta[f'in{i}'] = {
            'role': 'input', 'idx': i, 'type': 'plain-var', 'id': f'in{i}'}
        a._node_meta[f'out{i}'] = {
            'role': 'output', 'idx': i, 'type': 'plain-var', 'id': f'out{i}'}
    return a


BOTH = [StpDiffAnalyzer, StpLinearAnalyzer]


@pytest.mark.parametrize('cls', BOTH)
def test_both_sides_inject_identical_assertions(cls):
    """两端都固定：两个域产出**逐字相同**的断言。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(input1_r1 = 0hex00000001);',
        'ASSERT(input2_r1 = 0hex00000002);',
        'ASSERT(output1_r2 = 0hex00000000);',
        'ASSERT(output2_r2 = 0hex00000008);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_output_only_injects_only_output(cls):
    """只固定输出：输入一句都不注入。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', None, ['0x0', '0x8'])
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(output1_r2 = 0hex00000000);',
        'ASSERT(output2_r2 = 0hex00000008);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_input_only_injects_only_input(cls):
    """只固定输入：输出一句都不注入。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', ['0x1', '0x2'], None)
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(input1_r1 = 0hex00000001);',
        'ASSERT(input2_r1 = 0hex00000002);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_neither_side_raises_at_set_time(cls):
    a = _analyzer(cls)
    with pytest.raises(ValueError, match='至少需要固定一端'):
        a.set_fixed_path('branch', None, None)


@pytest.mark.parametrize('cls', BOTH)
def test_output_branch_count_mismatch_raises(cls):
    """只固定输出时也要校验分支数（原先输出侧是可选、校验不了）。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', None, ['0x0'])
    with pytest.raises(ValueError, match='输出'):
        a._apply_fixed_path_constraints()
