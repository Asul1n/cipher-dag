"""
统一差分分析器

根据配置选择 STP 或 MILP 后端进行差分分析。
"""

from typing import Dict, Any, List, Optional
from loguru import logger
from datetime import datetime
import os
import uuid

from services.constraint_builders import StpConstraintBuilder, MilpConstraintBuilder
from services.constraint_builders.base import ConstraintBuilder, ConstraintResult
from services.solvers.milp_solver import MilpSolver
from services.solvers.stp_solver import STPSolver
from services.analyzers.GraphParser import BaseGraphParser
from schemas.analysis_schema import SolveStatus, SearchMode, SearchConfig


class UnifiedDiffAnalyzer(BaseGraphParser):
    """
    统一差分分析器

    继承 BaseGraphParser，根据 target_engine 选择约束构建器和求解器。
    """

    def __init__(self, payload: Dict[str, Any], solver_config: Optional[Dict] = None):
        """
        初始化统一差分分析器

        Args:
            payload: 分析请求载荷
            solver_config: 求解器配置（可选）
        """
        super().__init__(payload)

        self.solver_config = solver_config or {}
        self.target_engine = self.solver_config.get('engine', 'stp')

        # 节点变量映射
        self.node_var_map: Dict[str, str] = {}

        # 创建约束构建器
        self.builder: ConstraintBuilder = self._create_builder()

        # 创建求解器
        self.solver = self._create_solver()

        logger.info(f"UnifiedDiffAnalyzer 初始化: engine={self.target_engine}")

    def _create_builder(self) -> ConstraintBuilder:
        """创建约束构建器"""
        config = {
            'block_size': self.block_size,
            'default_width': self.default_width,
            'round_num': self.round_num,
            'branch_num': self.branch_num,
        }

        if self.target_engine == 'milp':
            return MilpConstraintBuilder(config)
        else:
            return StpConstraintBuilder(config)

    def _create_solver(self):
        """创建求解器"""
        if self.target_engine == 'milp':
            return MilpSolver(
                solver_name='CBC',
                timeout=self.solver_config.get('timeout', 300)
            )
        else:
            return STPSolver(
                timeout=self.solver_config.get('timeout', 60)
            )

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
        """
        生成变量名

        Args:
            node_id: 节点 ID
            round_idx: 轮次

        Returns:
            str: 变量名
        """
        node = self.nodes.get(node_id)
        if not node:
            return None

        ntype = self._extract(node, 'type', 'unknown')

        if ntype == 'key-var':
            return None
        elif ntype == 'plain-var':
            # 根据入度判断是输入还是输出
            in_deg = self.in_degree.get(node_id, 0)
            out_deg = len(self.adj.get(node_id, []))

            if in_deg == 0:
                # 输入节点
                idx = self._get_input_idx(node_id)
                return f"input{idx}_r{round_idx}"
            elif out_deg == 0:
                # 输出节点
                idx = self._get_output_idx(node_id)
                return f"output{idx}_r{round_idx}"

        # 中间节点
        sanitized = node_id.replace('-', '_')
        return f"v_{ntype}_{sanitized}_r{round_idx}"

    def _get_input_idx(self, node_id: str) -> int:
        """获取输入节点索引"""
        # 简化实现：根据拓扑顺序
        idx = 1
        for nid in self.get_topological_order():
            if nid == node_id:
                return idx
            ntype = self._extract(self.nodes.get(nid), 'type', '')
            if ntype == 'plain-var' and self.in_degree.get(nid, 0) == 0:
                idx += 1
        return idx

    def _get_output_idx(self, node_id: str) -> int:
        """获取输出节点索引"""
        idx = 1
        for nid in self.get_topological_order():
            if nid == node_id:
                return idx
            ntype = self._extract(self.nodes.get(nid), 'type', '')
            if ntype == 'plain-var' and len(self.adj.get(nid, [])) == 0:
                idx += 1
        return idx

    # ------------------------------------------------------------------ #
    #  BaseGraphParser 钩子实现
    # ------------------------------------------------------------------ #

    def before_parse(self):
        """解析前钩子"""
        self.builder.current_round = self.current_round
        logger.info(f"--- 开始解析第 {self.current_round}/{self.round_num} 轮 ---")

    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        """
        节点发射钩子

        Args:
            node_id: 节点 ID
            node_type: 节点类型
            inputs: 输入节点 ID 列表
            props: 节点属性
        """
        r = self.current_round

        # 标准化 props
        if hasattr(props, 'model_dump'):
            local_props = props.model_dump()
        elif hasattr(props, 'dict'):
            local_props = props.dict()
        elif isinstance(props, dict):
            local_props = props.copy()
        else:
            local_props = {}

        # 获取目标变量
        dst_var = self.get_var(node_id, r)
        if not dst_var:
            logger.debug(f"跳过节点 {node_id} (key-var)")
            return

        # 声明变量
        self.builder.declare_variable(dst_var, self.default_width)

        # 获取源变量
        src_vars = []
        for sid in inputs:
            v = self.get_var(sid, r)
            if v:
                src_vars.append(v)
                self.builder.declare_variable(v, self.default_width)

        logger.debug(f"[R{r}] {node_id} ({node_type}) -> dst={dst_var}, srcs={src_vars}")

        # 构建节点约束
        local_props['_node_id'] = node_id
        local_props['width'] = self.default_width

        self.builder.build_node(node_type, dst_var, src_vars, local_props)

    def after_parse(self, order: List[str]):
        """
        解析后钩子

        Args:
            order: 拓扑排序结果
        """
        if self.current_round < self.round_num:
            return

        logger.info("图解析完成，开始后处理")

        # 添加初始非零约束
        input_vars = []
        for nid in order:
            ntype = self._extract(self.nodes.get(nid), 'type', '')
            if ntype == 'plain-var' and self.in_degree.get(nid, 0) == 0:
                v = self.get_var(nid, 1)
                if v:
                    input_vars.append(v)

        self.builder.add_initial_nonzero_constraint(input_vars)

        # 设置目标函数（仅 MILP）
        if self.target_engine == 'milp':
            objective = self.solver_config.get('objective', 'max_probability')
            if objective == 'max_probability':
                self.builder.set_objective_max_probability()
            elif objective == 'min_active_sbox':
                self.builder.set_objective_min_active_sbox()

    def link_rounds(self, r: int):
        """
        轮间连接钩子

        Args:
            r: 当前轮次
        """
        # 获取第 r 轮输出和第 r+1 轮输入
        output_vars = []
        input_vars = []

        for nid in self.nodes:
            ntype = self._extract(self.nodes.get(nid), 'type', '')
            if ntype == 'plain-var':
                in_deg = self.in_degree.get(nid, 0)
                out_deg = len(self.adj.get(nid, []))

                if out_deg == 0:
                    # 输出节点
                    output_vars.append(self.get_var(nid, r))
                elif in_deg == 0:
                    # 输入节点
                    input_vars.append(self.get_var(nid, r + 1))

        # 按索引排序匹配
        output_vars = sorted([v for v in output_vars if v])
        input_vars = sorted([v for v in input_vars if v])

        self.builder.link_rounds(r, output_vars, input_vars)

    # ------------------------------------------------------------------ #
    #  分析入口
    # ------------------------------------------------------------------ #

    def analyze(self, search_config: Optional[SearchConfig] = None) -> Dict[str, Any]:
        """
        执行差分分析

        Args:
            search_config: 搜索配置

        Returns:
            Dict[str, Any]: 分析结果
        """
        start_time = datetime.now()

        try:
            # 1. 解析图，构建约束
            self.parse()

            # 2. 获取约束结果
            constraints = self.builder.get_result()

            # 3. 求解
            config = search_config or SearchConfig(mode=SearchMode.SINGLE, params={})
            config_dict = {
                'mode': config.mode.value,
                'timeout': self.solver_config.get('timeout', 300),
                'gap': self.solver_config.get('gap', 0.01),
                **config.params
            }

            solutions = self.solver.solve(constraints, config_dict)

            # 4. 构建结果
            elapsed = (datetime.now() - start_time).total_seconds() * 1000

            result = {
                'status': 'success',
                'domain': 'differential',
                'task_type': 'diff_auto_search',
                'data': {
                    'solve_status': self.solver.get_status().value,
                    'found_paths': [{'round_index': i, 'input_pattern': sol} for i, sol in enumerate(solutions)],
                    'total_count': len(solutions),
                    'is_exhausted': False,
                    'engine': self.target_engine,
                },
                'execution_time': elapsed,
            }

            # 添加 MILP 专属字段
            if self.target_engine == 'milp':
                result['data']['statistics'] = self.solver.get_statistics()
                result['data']['objective_value'] = self.solver.get_objective_value()

            logger.info(f"分析完成: status={result['data']['solve_status']}, paths={len(solutions)}, time={elapsed}ms")

            return result

        except Exception as e:
            logger.error(f"分析失败: {e}")
            return {
                'status': 'error',
                'message': str(e),
                'execution_time': (datetime.now() - start_time).total_seconds() * 1000,
            }

    def export_model(self, output_dir: str = "generated_milp") -> Optional[str]:
        """
        导出 MILP 模型（仅 MILP 引擎）

        Args:
            output_dir: 输出目录

        Returns:
            Optional[str]: 导出的文件路径
        """
        if self.target_engine != 'milp':
            logger.warning("仅 MILP 引擎支持模型导出")
            return None

        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_r{self.round_num}_{timestamp}.lp"
        filepath = os.path.join(output_dir, filename)

        constraints = self.builder.get_result()
        self.solver.export_to_file(constraints, filepath)

        return filepath