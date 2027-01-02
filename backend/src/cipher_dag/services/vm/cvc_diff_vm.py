import re
from loguru import logger
from typing import List, Dict, Any, Optional, Set
from .base_vm import BaseVariableManager 

class DiffCvcVariableManager(BaseVariableManager):
    """
    差分/线性分析模式下的 CVC 变量管理器。
    
    该类专门用于 CVC 格式的代码生成，能够自动识别节点在密码算法中的角色（输入、输出、密钥或中间变量），
    并为其分配符合 CVC 语法规范的 BITVECTOR 声明。
    """
    def __init__(self, solver: Any, round_num: int, default_width: int):
        """
        初始化变量管理器
        
        @param solver:        求解器工具对象，用于生成特定的变量命名（如 solver.input1_At_Round）。
        @param round_num:     当前分析的轮数，用于给变量名添加轮次后缀（如 _r1）。
        @param default_width: 默认位宽，当节点未指定位宽时使用此参数。
        """
        super().__init__()
        self.solver = solver
        self.round_num = round_num
        self.default_width = default_width
        
        # 内部流水号计数器：用于区分系统输入、输出和密钥的顺序
        self.in_idx = 1
        self.out_idx = 1
        self.key_idx = 1
        
        # 存储所有生成的 CVC 声明语句（例如 "v_1 : BITVECTOR(32);"）
        self.declarations: List[str] = []
        # 映射表：NodeID (原始 ID) -> CVC_Variable_Name (转换后的 CVC 变量名)
        self.node_to_var: Dict[str, str] = {}
        self.node_info: Dict[str, Dict[str, Any]] = {}
        # 存储节点原始对象，方便随时获取最新的 props.name
        self.node_pool: Dict[str, Any] = {}
        # 记录已经声明过的变量名，防止重复声明
        self.declared_vars: Set[str] = set()

    def build_variable_pool(self, nodes: List[Any], adj: Dict[str, List[str]], in_degree: Dict[str, int]):
        """
        根据图结构预分配所有变量名并生成 CVC 声明。
        
        该方法会遍历所有节点，根据入度和出度判断节点是系统输入、系统输出还是中间计算节点。
        
        @param nodes:     计算图中的所有节点对象列表。
        @param adj:       图的邻接表，用于通过出度判断是否为系统最终输出。
        @param in_degree: 节点的入度表，用于通过入度判断是否为原始系统输入。
        @return:          返回建立好的 NodeID 到 CVC 变量名的映射字典。
        """
        self.declarations.append("% --------------------------------------")
        self.declarations.append("% --- Declarations ---")
        self.declarations.append("% --------------------------------------")

        for node in nodes:
            nid = node.id if hasattr(node, 'id') else node.get('id')
            ntype = getattr(node, 'type', None) or node.get('type')

            # 过滤密钥变量            
            if ntype == "key-var":
                logger.info(f"VM: 检测到密钥节点 {nid}，跳过 CVC 变量声明生成")
                # 依然放入 pool 记录，以便 get_var 能识别这是 key 但不返回变量名
                self.node_pool[nid] = node 
                continue

            self.node_pool[nid] = node
            
            # 预声明所有轮次的变量
            for r in range(1, self.round_num + 1):
                self._ensure_declared(nid, r)

        logger.info(f"变量池构建完成：共加载 {len(self.node_pool)} 个节点配置")
    
    def _get_clean_name(self, node_id: str) -> str:
        """
        获取节点的前端命名，并清洗掉非法字符
        """
        node = self.node_pool.get(node_id)
        if not node:
            return node_id.replace('-', '_')

        # 优先获取前端定义的 name (如 X1, xor_1)
        # 兼容处理 Pydantic (node.name) 或 dict (node['name'])
        raw_name = getattr(node, 'name', None) or node.get('name')
        
        if not raw_name:
            # 如果没名字，用 ID 兜底
            raw_name = node_id.split('-')[-1]
            
        # CVC 变量名不能有减号，统一换成下划线
        return raw_name.replace('-', '_')
    
    def _ensure_declared(self, node_id: str, round_idx: int):
        """
        内部方法：确保变量在 CVC 文件头部已声明
        """
        node = self.node_pool.get(node_id)
        if not node: return

        # 再次确认类型，防止误触
        ntype = getattr(node, 'type', None) or node.get('type')
        if ntype == "key-var":
            return
        
        var_name = f"{self._get_clean_name(node_id)}_r{round_idx}"
        
        if var_name not in self.declared_vars:
            # 获取位宽
            props = getattr(node, 'props', {})
            if hasattr(props, 'dict'): props = props.dict()
            width = props.get('bitwidth', self.default_width)
            
            self.declarations.append(f"{var_name} : BITVECTOR({width});")
            self.declared_vars.add(var_name)

    def _generate_node_variable_name(self, node_id: str, round_idx: int) -> str:
        """
        根据节点元数据和轮次索引，生成符合 CVC 语法的标准化变量名。
        
        该方法实现了图节点到密码学语义变量名的映射：
        1. 系统级状态变量（输入/输出）: 调用 Difference 类的 At_Round 序列化方法。
        2. 密钥变量 (User Key): 映射为 key_{node_id}_r{round}。
        3. 算子中间变量 (Intermediate): 映射为 v_{type}_{node_id}_r{round}。

        @param node_id:   图节点的唯一标识符。
        @param round_idx: 当前处理的迭代轮次 (1-indexed)。
        @return:          经过标准化的 CVC 标识符字符串。
        """
        node_meta = self.node_info.get(node_id)
        if not node_meta:
            raise ValueError(f"Metadata missing for NodeID: {node_id}")

        node_role = node_meta.get("role")
        node_type = node_meta.get("type", "op")
        
        # 清洗 ID 格式，确保符合 CVC 标识符规范（不允许横杠）
        sanitized_id = node_id.replace('-', '_')

        # --- 1. 处理外部接口变量 (External Interface Variables) ---
        # 映射到 solver (Difference 类) 中的标准化命名逻辑，如 input1_r1
        if node_role == "input":
            method_name = f"input{node_meta['idx']}_At_Round"
            return getattr(self.solver, method_name)(round_idx)
        
        if node_role == "output":
            method_name = f"output{node_meta['idx']}_At_Round"
            return getattr(self.solver, method_name)(round_idx)

        # --- 2. 处理密钥变量 (Key Schedule Variables) ---
        if node_type == "key-var":
            return f"key_{sanitized_id}_r{round_idx}"

        # --- 3. 处理中间变换变量 (Internal Transformation Variables) ---
        # 格式：v_{operator}_{id}_r{round}
        # 示例：v_xor_node_8ivYAGuM_r1
        operator_prefix = node_type.replace('cipher-', '').lower()
        return f"v_{operator_prefix}_{sanitized_id}_r{round_idx}"

    def get_var(self, node_id: str, round_idx: int = 1) -> Optional[str]:
        """
        根据节点 ID 获取其在 CVC 中对应的变量名。
        
        @param node_id: 计算图中的节点唯一标识。
        @return:        对应的 CVC 变量字符串，若不存在则返回 None。
        """
        node = self.node_pool.get(node_id)
        if node_id not in self.node_pool:
            return None
        
        ntype = getattr(node, 'type', None) or node.get('type')
        if ntype == "key-var":
            return None
        
        return f"{self._get_clean_name(node_id)}_r{round_idx}"

    def add_custom_declaration(self, name: str, width: int):
        """
        手动添加辅助变量声明。
        
        常用于算子处理器（Operator Handler）内部生成临时的中间变量（如进位变量、概率权重等）。
        
        @param name:  辅助变量的名称。
        @param width: 变量的位宽。
        """
        stmt = f"{name} : BITVECTOR({width});"
        if stmt not in self.declarations:
            self.declarations.append(stmt)