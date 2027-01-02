# backend/tests/unit/test_impossible_analyzer.py

import pytest
from cipher_dag.services.analyzers.stp_impossible_analyzer import StpImpossibleAnalyzer


class TestImpossibleAnalyzer:
    """不可能差分分析器单元测试"""

    @pytest.fixture
    def sample_payload(self):
        """测试用 payload"""
        return {
            'basicParams': {
                'algorithmName': 'LEA',
                'roundNum': 6,
                'blockSize': 64,
                'branchNum': 4
            },
            'roundFunction': {
                'nodes': [],
                'edges': []
            },
            'inputDiff': '00000001',
            'outputDiff': '80000000'
        }

    def test_init_with_valid_payload(self, sample_payload):
        """测试初始化"""
        analyzer = StpImpossibleAnalyzer(sample_payload)

        assert analyzer.algorithm_name == 'LEA'
        assert analyzer.round_num == 6
        assert analyzer.block_size == 64
        assert analyzer.branch_num == 4
        assert analyzer.input_diff == '00000001'
        assert analyzer.output_diff == '80000000'

    def test_init_with_branch_mode(self):
        """测试分支输入模式"""
        payload = {
            'basicParams': {
                'algorithmName': 'TEST',
                'roundNum': 4,
                'blockSize': 64,
                'branchNum': 2
            },
            'roundFunction': {
                'nodes': [],
                'edges': []
            },
            'inputMode': 'branch',
            'inputBranches': ['0001', '0000'],
            'outputBranches': ['8000', '0000']
        }

        analyzer = StpImpossibleAnalyzer(payload)

        # 应该转换为目标状态
        # 由于 branch_num=2, block_size=64, 每个 branch 32位 = 8 hex chars
        # 输入：'0001' -> '00010000', '0000' -> '00000000'
        # 组合：'0001000000000000'
        assert '0001' in analyzer.input_diff
        assert '8000' in analyzer.output_diff

    def test_apply_impossible_constraints(self, sample_payload):
        """测试不可能差分约束生成"""
        analyzer = StpImpossibleAnalyzer(sample_payload)

        # 添加一些输入节点元数据
        analyzer._input_idx = {'node1': 1, 'node2': 2}
        analyzer._output_idx = {'node3': 1, 'node4': 2}

        # 添加节点元数据
        analyzer._node_meta = {
            'node1': {'role': 'input', 'idx': 1, 'type': 'plain-var', 'id': 'node1'},
            'node2': {'role': 'input', 'idx': 2, 'type': 'plain-var', 'id': 'node2'},
            'node3': {'role': 'output', 'idx': 1, 'type': 'plain-var', 'id': 'node3'},
            'node4': {'role': 'output', 'idx': 2, 'type': 'plain-var', 'id': 'node4'},
        }

        analyzer._apply_impossible_constraints()

        # 验证约束是否添加
        assert len(analyzer.constraints) > 0

        # 验证约束内容
        constraint_str = ' '.join(analyzer.constraints)
        assert 'ASSERT' in constraint_str
        # 应该包含输入或输出差分约束
        assert 'input1_r1' in constraint_str or 'output1_r' in constraint_str

    def test_build_result_generates_cvc(self, sample_payload):
        """测试构建结果生成 CVC 代码"""
        analyzer = StpImpossibleAnalyzer(sample_payload)

        # 添加一些变量和约束
        analyzer.variables = {'input1_r1': 'input1_r1 : BITVECTOR(16);'}
        analyzer.constraints = ['ASSERT(input1_r1 = 0hex0001);']

        # 添加输入节点
        analyzer._input_idx = {'node1': 1}

        result = analyzer._build_result()

        # 验证结果结构
        assert 'cvc' in result
        assert 'file_path' in result
        assert 'input_diff' in result
        assert 'output_diff' in result

        # 验证 CVC 内容
        assert 'BITVECTOR' in result['cvc']
        assert 'ASSERT' in result['cvc']
        assert 'QUERY(FALSE);' in result['cvc']

    def test_get_namespace(self, sample_payload):
        """测试命名空间"""
        analyzer = StpImpossibleAnalyzer(sample_payload)
        assert analyzer._get_namespace() == 'stp/dif'

    def test_with_empty_graph(self):
        """测试空图情况"""
        payload = {
            'basicParams': {
                'algorithmName': 'EMPTY',
                'roundNum': 1,
                'blockSize': 32,
                'branchNum': 2
            },
            'roundFunction': {
                'nodes': [],
                'edges': []
            },
            'inputDiff': '0000',
            'outputDiff': 'FFFF'
        }

        analyzer = StpImpossibleAnalyzer(payload)

        assert analyzer.algorithm_name == 'EMPTY'
        assert analyzer.round_num == 1
        assert len(analyzer.nodes) == 0

    def test_with_missing_diff_values(self):
        """测试缺少差分值的情况"""
        payload = {
            'basicParams': {
                'algorithmName': 'TEST',
                'roundNum': 2,
                'blockSize': 32,
                'branchNum': 2
            },
            'roundFunction': {
                'nodes': [],
                'edges': []
            }
            # 故意不提供 inputDiff 和 outputDiff
        }

        analyzer = StpImpossibleAnalyzer(payload)

        # 应该能够初始化，但在应用约束时会跳过
        assert analyzer.input_diff is None
        assert analyzer.output_diff is None

        # 调用 _apply_impossible_constraints 应该不会崩溃
        analyzer._apply_impossible_constraints()
        # 应该没有添加约束
        assert len(analyzer.constraints) == 0