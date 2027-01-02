from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from loguru import logger


class BaseAnalyzer(ABC):
    """
    密码分析器抽象基类
    提供图解析、变量管理等公共逻辑
    """

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        self.payload = payload
        self.config = config or {}

        # 提取基本参数
        basic_params = payload.get('basicParams', {})
        self.algorithm_name = basic_params.get('algorithmName', 'Unknown')
        self.round_num = int(basic_params.get('roundNum', 1))
        self.block_size = int(basic_params.get('blockSize', 32))
        self.branch_num = int(basic_params.get('branchNum', 4))

        # 图数据
        round_function = payload.get('roundFunction', {})
        self.nodes = round_function.get('nodes', [])
        self.edges = round_function.get('edges', [])

        # 约束系统
        self.user_constraints: List[Dict] = []

        # 结果存储
        self.variables: Dict[str, str] = {}
        self.constraints: List[str] = []
        self.weight_vars: List[str] = []

        logger.info(f"初始化分析器: {self.algorithm_name}, rounds={self.round_num}")

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        """设置用户约束（差分/线性通用）"""
        self.user_constraints = constraints
        logger.info(f"设置用户约束: {len(constraints)} 条")

    def parse(self) -> Dict[str, Any]:
        """
        解析图并生成约束（模板方法）

        Workflow:
        1. 遍历所有轮次，调用 _parse_round
        2. 应用用户约束
        3. 构建最终结果
        """
        logger.info("开始图解析...")

        # 1. 遍历所有轮次
        for round_idx in range(1, self.round_num + 1):
            logger.debug(f"解析第 {round_idx} 轮")
            self._parse_round(round_idx)

        # 2. 应用用户约束
        if self.user_constraints:
            self._apply_user_constraints()

        # 3. 构建结果
        result = self._build_result()

        logger.info(f"图解析完成: {len(self.constraints)} 条约束")
        return result

    @abstractmethod
    def _parse_round(self, round_idx: int) -> None:
        """解析单轮约束（子类实现）"""
        pass

    @abstractmethod
    def _get_namespace(self) -> str:
        """获取算子命名空间"""
        pass

    @abstractmethod
    def _build_result(self) -> Dict[str, Any]:
        """构建最终结果"""
        pass

    @abstractmethod
    def _apply_user_constraints(self) -> None:
        """应用用户约束"""
        pass

    def ensure_declaration(self, var_name: str, width: int) -> None:
        """确保变量已声明"""
        if var_name not in self.variables:
            decl = f"{var_name} : BITVECTOR({width});"
            self.variables[var_name] = decl
            logger.debug(f"声明变量: {decl}")

    def _find_node(self, node_id: str) -> Optional[Dict]:
        """查找节点"""
        for node in self.nodes:
            if node.get('id') == node_id:
                return node
        return None

    def get_var(self, node_id: str, round_idx: int) -> str:
        """
        获取节点在指定轮次的变量名

        Args:
            node_id: 节点ID
            round_idx: 轮次（从1开始）

        Returns:
            变量名（如 "input1_r1", "v_xor_node123_r2"）
        """
        node = self._find_node(node_id)
        if not node:
            logger.warning(f"节点不存在: {node_id}")
            return ""

        node_type = node.get('type', '')
        node_category = node.get('category', '')
        label = node.get('label', '')

        # 检查是否为输入或输出节点
        is_input = node_category == 'input' or 'input' in node_type
        is_output = node_category == 'output' or 'output' in node_type

        if is_input:
            return f"{label}_r{round_idx}"
        elif is_output:
            return f"{label}_r{round_idx}"
        else:
            # 中间节点
            return f"v_{node_type}_{node_id}_r{round_idx}"