"""固定路径处理器单元测试。"""
from unittest.mock import patch
import pytest
from cipher_dag.services.fixed_path import run_fixed_path
from cipher_dag.services.fixed_path.differential_stp import FixedDifferentialStpHandler


class TestDispatch:
    def test_unsupported_domain_raises(self):
        """不支持的 (domain, engine) 组合抛 ValueError。"""
        with pytest.raises(ValueError, match='不支持的固定路径分析类型'):
            run_fixed_path({
                'domain': 'linear',
                'solverConfig': {'engine': 'milp'},  # linear+stp 已支持；milp 未注册
            })

    def test_missing_diff_raises(self):
        """两端都留空才报错（原先只校验输入；现在只固定输出也合法）。"""
        with pytest.raises(ValueError, match='至少需要固定一端'):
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
        with patch('cipher_dag.services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, trails)
            result = handler.handle()

        assert result['solve_status'] == 'sat'
        assert result['trail_count'] == 2
        assert result['total_probability'] == pytest.approx(2 * 2.0 ** -32)
        assert result['is_impossible'] is False
        assert result['round_num'] == 2
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}
        MockSolver.return_value.deadline_budget.assert_called_once_with()

    def test_no_trails_means_impossible(self):
        """无轨迹 → unsat / is_impossible；io_map 仍返回。"""
        handler = FixedDifferentialStpHandler(self._payload())
        with patch('cipher_dag.services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.differential_stp.STPSolver') as MockSolver:
            self._patch_analyzer(MockAnalyzer, MockSolver, [])
            result = handler.handle()

        assert result['solve_status'] == 'unsat'
        assert result['is_impossible'] is True
        assert result['total_probability'] == 0
        assert result['io_map'] == {'inputs': ['in_a', 'in_b'], 'outputs': ['out_a']}

    def test_weight_threshold_caps_optimal_search(self):
        """阈值 10 时 optimal 直接以 10 为上界，不再计算理论最大权重。"""
        payload = self._payload()
        payload['solverConfig'] = {
            'engine': 'stp', 'timeout': 30,
            'fixedStrategy': 'optimal', 'weightThreshold': 10,
        }
        handler = FixedDifferentialStpHandler(payload)
        with patch('cipher_dag.services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            solver = MockSolver.return_value
            solver._run_optimal_search.return_value = []
            result = handler.handle()

        cvc_arg = solver._run_optimal_search.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex000a));' in cvc_arg
        assert solver._run_optimal_search.call_args[0][1] == 10
        assert result['solve_status'] == 'unsat'
        solver.deadline_budget.assert_called_once_with()

    def test_weight_threshold_caps_both_sides_cvc(self):
        """两端固定：注入的 CVC 必须带权重上限，run_fixed_path 收到它。"""
        payload = self._payload()
        payload['solverConfig'] = {
            'engine': 'stp', 'timeout': 30,
            'fixedStrategy': 'enumerate', 'weightThreshold': 6,
        }
        handler = FixedDifferentialStpHandler(payload)
        with patch('cipher_dag.services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            solver = MockSolver.return_value
            solver.run_fixed_path.return_value = []
            handler.handle()

        cvc_arg = solver.run_fixed_path.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex0006));' in cvc_arg


    def test_negative_weight_threshold_treated_as_unlimited(self):
        """负数阈值按 0（不限）处理，不应注入权重上限。"""
        payload = self._payload()
        payload['solverConfig'] = {
            'engine': 'stp', 'timeout': 30,
            'fixedStrategy': 'enumerate', 'weightThreshold': -5,
        }
        handler = FixedDifferentialStpHandler(payload)
        with patch('cipher_dag.services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            solver = MockSolver.return_value
            solver.run_fixed_path.return_value = []
            handler.handle()

        cvc_arg = solver.run_fixed_path.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight' not in cvc_arg


class TestFixedLinearStpHandlerThreshold:
    def test_linear_cvc_gets_weight_cap(self):
        """线性 handler 同样把阈值注入 CVC（线性分析器本身没有该上限）。"""
        from cipher_dag.services.fixed_path.linear_stp import FixedLinearStpHandler

        payload = {
            'basicParams': {'algorithmName': 'T', 'roundNum': 1, 'blockSize': 32, 'branchNum': 2},
            'roundFunction': {'nodes': [], 'edges': []},
            'domain': 'linear', 'inputMode': 'branch',
            'inputDiff': ['0x8', '0x8'],
            'outputDiff': ['0x0', '0x0'],
            'solverConfig': {'engine': 'stp', 'timeout': 30,
                             'fixedStrategy': 'enumerate', 'weightThreshold': 6},
        }
        with patch('cipher_dag.services.fixed_path.linear_stp.StpLinearAnalyzer') as MockAnalyzer, \
             patch('cipher_dag.services.fixed_path.linear_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {
                'cvc': 'total_weight : BITVECTOR(16);\nQUERY(FALSE);\nCOUNTEREXAMPLE;\n',
                'file_path': 'x',
            }
            inst._input_idx = {'in_a': 1}
            inst._output_idx = {'out_a': 1}
            inst.default_width = 16
            inst.block_size = 32
            solver = MockSolver.return_value
            solver.run_fixed_path.return_value = []
            FixedLinearStpHandler(payload).handle()

        cvc_arg = solver.run_fixed_path.call_args[0][0]
        assert 'ASSERT(BVLE(total_weight, 0hex0006));' in cvc_arg
