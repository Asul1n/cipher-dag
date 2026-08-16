"""固定路径处理器单元测试。"""
from unittest.mock import patch
import pytest
from services.fixed_path import run_fixed_path
from services.fixed_path.differential_stp import FixedDifferentialStpHandler


class TestDispatch:
    def test_unsupported_domain_raises(self):
        """不支持的 (domain, engine) 组合抛 ValueError。"""
        with pytest.raises(ValueError, match='不支持的固定路径分析类型'):
            run_fixed_path({
                'domain': 'linear',
                'solverConfig': {'engine': 'milp'},  # linear+stp 已支持；milp 未注册
            })

    def test_missing_diff_raises(self):
        """缺少 inputDiff/outputDiff 抛 ValueError。"""
        with pytest.raises(ValueError, match='inputDiff'):
            run_fixed_path({
                'domain': 'differential',
                'solverConfig': {'engine': 'stp'},
                'inputMode': 'state',
            })


class TestFixedDifferentialStpHandler:
    def _payload(self):
        return {
            'basicParams': {
                'algorithmName': 'T', 'roundNum': 2, 'blockSize': 64,
                'branchNum': 2, 'roundFunction': 'F',
            },
            'roundFunction': {'nodes': [], 'edges': []},
            'mode': 'fixed',
            'isLastRoundDifferent': False,
            'domain': 'differential',
            'inputMode': 'branch',
            'inputDiff': ['0x1', '0x2'],
            'outputDiff': ['0x0', '0x8'],
            'solverConfig': {'engine': 'stp', 'timeout': 30},
        }

    @staticmethod
    def _patch_analyzer(MockAnalyzer, MockSolver, trails):
        inst = MockAnalyzer.return_value
        inst.parse.return_value = {'cvc': 'QUERY(FALSE);', 'file_path': 'x'}
        inst._input_idx = {'in_a': 1, 'in_b': 2}
        inst._output_idx = {'out_a': 1}
        inst_solver = MockSolver.return_value
        inst_solver.run_fixed_path.return_value = trails

    def test_builds_result_with_probability(self):
        """两条同权重轨迹 → total_probability = 2·2^-32；响应含 io_map。"""
        handler = FixedDifferentialStpHandler(self._payload())
        trails = [
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
        ]
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, trails)
            result = handler.handle()

        assert result['solve_status'] == 'sat'
        assert result['trail_count'] == 2
        assert result['total_probability'] == pytest.approx(2 * 2.0 ** -32)
        assert result['is_impossible'] is False
        assert result['round_num'] == 2
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}

    def test_no_trails_means_impossible(self):
        """无轨迹 → unsat / is_impossible；io_map 仍返回。"""
        handler = FixedDifferentialStpHandler(self._payload())
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, [])
            result = handler.handle()

        assert result['solve_status'] == 'unsat'
        assert result['is_impossible'] is True
        assert result['total_probability'] == 0
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}
