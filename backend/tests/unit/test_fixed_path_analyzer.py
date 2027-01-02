"""StpDiffAnalyzer.set_fixed_path 单元测试。"""
import pytest
from cipher_dag.schemas.algrithm_model import CipherRequest
from cipher_dag.services.analyzers.stp_diff_analyzer import StpDiffAnalyzer


def _build_analyzer(branch_num=2, round_num=2, block_size=64):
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
    analyzer = StpDiffAnalyzer(CipherRequest(**payload))
    analyzer._input_idx = {f'in{i}': i for i in range(1, branch_num + 1)}
    analyzer._output_idx = {f'out{i}': i for i in range(1, branch_num + 1)}
    analyzer._node_meta = {}
    for i in range(1, branch_num + 1):
        analyzer._node_meta[f'in{i}'] = {
            'role': 'input', 'idx': i, 'type': 'plain-var', 'id': f'in{i}'}
        analyzer._node_meta[f'out{i}'] = {
            'role': 'output', 'idx': i, 'type': 'plain-var', 'id': f'out{i}'}
    return analyzer


class TestSetFixedPath:
    def test_branch_mode_fixes_all_branches(self):
        """branch 模式：每个分支都被固定（回归修复只固定 idx==1 的 bug）。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
        a._apply_fixed_path_constraints()
        stmts = a.backend.constraints
        assert 'ASSERT(input1_r1 = 0hex00000001);' in stmts
        assert 'ASSERT(input2_r1 = 0hex00000002);' in stmts
        assert 'ASSERT(output1_r2 = 0hex00000000);' in stmts
        assert 'ASSERT(output2_r2 = 0hex00000008);' in stmts

    def test_state_mode_splits_full_state(self):
        """state 模式：完整状态按分支位宽切分后逐分支固定。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path(
            'state',
            '0x0000000100000002',
            '0x0000000000000008',
        )
        a._apply_fixed_path_constraints()
        stmts = a.backend.constraints
        assert 'ASSERT(input1_r1 = 0hex00000001);' in stmts
        assert 'ASSERT(input2_r1 = 0hex00000002);' in stmts
        assert 'ASSERT(output2_r2 = 0hex00000008);' in stmts

    def test_branch_count_mismatch_raises(self):
        """输入差分分支数与实际输入节点数不符时抛 ValueError。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1'], ['0x0', '0x8'])
        with pytest.raises(ValueError, match='输入差分分支数'):
            a._apply_fixed_path_constraints()

    def test_no_fixed_path_is_noop(self):
        """未设置固定路径时注入为 no-op。"""
        a = _build_analyzer(branch_num=2)
        a._apply_fixed_path_constraints()
        assert a.backend.constraints == []

    def test_fixed_path_applied_after_user_constraints(self):
        """固定路径约束应注入到 backend.constraints（before QUERY）。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
        a._apply_fixed_path_constraints()
        assert len(a.backend.constraints) == 4
