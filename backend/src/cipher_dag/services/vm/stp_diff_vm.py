import re
from typing import List, Optional, Dict, Any, Set
from cipher_dag.schemas.cipher_config import CipherConfig
from loguru import logger


class StpVariableManager:
    def __init__(self, config: CipherConfig, round_num: int, default_width: int):
        self.config = config          
        self.round_num = round_num
        self.default_width = default_width
        
        self.declarations: List[str] = []
        self.declared_vars: Set[str] = set()
        self.node_pool: Dict[str, Any] = {}
        self.node_info: Dict[str, Dict[str, Any]] = {}

    # ------------------------------------------------------------------ #
    #  公共 API
    # ------------------------------------------------------------------ #

    def build_variable_pool(self, nodes: List[Any], adj: Dict[str, List[str]], in_degree: Dict[str, int]):
        # 阶段 1：建池
        for node in nodes:
            nid = self._extract_field(node, 'id')
            if nid is None:
                continue
            self.node_pool[nid] = node

        # 阶段 2：推断角色
        inputs, outputs, intermediates, keys = [], [], [], []

        for nid, node in self.node_pool.items():
            ntype = self._extract_field(node, 'type', '')
            explicit_role = self._extract_field(node, 'role', None)

            if ntype == 'key-var' or explicit_role == 'key':
                keys.append(nid)
                self.node_info[nid] = {'role': 'key', 'idx': None, 'type': 'key-var'}
                continue
            if explicit_role == 'input':
                inputs.append(nid)
                continue
            if explicit_role == 'output':
                outputs.append(nid)
                continue

            out_degree = len(adj.get(nid, []))
            indeg = in_degree.get(nid, 0)

            if indeg == 0 and out_degree > 0:
                inputs.append(nid)
            elif out_degree == 0 and indeg > 0:
                outputs.append(nid)
            else:
                intermediates.append(nid)

        inputs.sort(key=self._node_sort_key)
        outputs.sort(key=self._node_sort_key)

        for idx, nid in enumerate(inputs, start=1):
            self.node_info[nid] = {'role': 'input', 'idx': idx, 'type': self._extract_field(self.node_pool[nid], 'type')}
        for idx, nid in enumerate(outputs, start=1):
            self.node_info[nid] = {'role': 'output', 'idx': idx, 'type': self._extract_field(self.node_pool[nid], 'type')}
        for nid in intermediates:
            self.node_info[nid] = {'role': 'intermediate', 'idx': None, 'type': self._extract_field(self.node_pool[nid], 'type')}

        # 阶段 3：生成声明
        self.declarations.append("% --------------------------------------")
        self.declarations.append("% --- Declarations ---")
        self.declarations.append("% --------------------------------------")

        for r in range(1, self.round_num + 1):
            for nid in self.node_pool:
                self._ensure_declared(nid, r)

        logger.info(
            f"VM: {len(self.node_pool)} 节点 "
            f"({len(inputs)} 输入, {len(outputs)} 输出, {len(keys)} 密钥, {len(intermediates)} 中间)"
        )

    def system_input_name(self, idx: int, r: int) -> str:
        assert 1 <= idx <= self.config.branch_number
        return f"input{idx}_r{r}"

    def system_output_name(self, idx: int, r: int) -> str:
        assert 1 <= idx <= self.config.branch_number
        return f"output{idx}_r{r}"

    def resolve_name(self, node_id: str, round_idx: int = 1) -> Optional[str]:
        node_id = str(node_id).strip()

        # 如果 node_id 不在 node_info，fallback 生成名字
        # 这能防止 Pydantic/dict 类型差异导致的 key 不匹配
        if node_id not in self.node_info:
            logger.error(
                f"VM: node_id='{node_id}' 不在 node_info 中! "
                f"已知 keys 样例={list(self.node_info.keys())[:3]}"
            )
            # Fallback：按 intermediate 规则生成，确保不返回 None
            sanitized = node_id.replace('-', '_')
            return f"v_fallback_{sanitized}_r{round_idx}"
        meta = self.node_info[node_id]
        role = meta.get('role')

        if role == 'input':
            return self.system_input_name(meta['idx'], round_idx)
        if role == 'output':
            return self.system_output_name(meta['idx'], round_idx)
        if role == 'key':
            return None

        prefix = (meta.get('type') or 'op').replace('cipher-', '').replace('-', '_').lower()
        sanitized = node_id.replace('-', '_')
        return f"v_{prefix}_{sanitized}_r{round_idx}"


    def resolve_name(self, node_id: str, round_idx: int = 1) -> Optional[str]:
        if node_id not in self.node_info:
            return None

        meta = self.node_info[node_id]
        role = meta.get('role')

    def get_var(self, node_id: str, round_idx: int = 1) -> Optional[str]:
        """算子层调用入口"""
        return self.resolve_name(node_id, round_idx)

    def add_custom_declaration(self, name: str, width: int):
        """算子声明临时变量（如 w_vec, w_val）"""
        if name in self.declared_vars:
            return
        self.declarations.append(f"{name} : BITVECTOR({width});")
        self.declared_vars.add(name)

    # ------------------------------------------------------------------ #
    #  内部方法
    # ------------------------------------------------------------------ #
    
    def _ensure_declared(self, node_id: str, round_idx: int):
        if node_id not in self.node_info:
            return

        meta = self.node_info[node_id]
        if meta.get('role') == 'key':
            return 

        var_name = self.resolve_name(node_id, round_idx)
        if var_name is None or var_name in self.declared_vars:
            return

        width = self._extract_width(self.node_pool.get(node_id))
        self.declarations.append(f"{var_name} : BITVECTOR({width});")
        self.declared_vars.add(var_name)

    @staticmethod
    def _extract_field(obj: Any, field: str, default: Any = None) -> Any:
        """兼容 Pydantic v1/v2 / dict / 对象"""
        if obj is None:
            return default
        if hasattr(obj, 'model_dump'):
            return obj.model_dump().get(field, default)
        if hasattr(obj, 'dict'):
            return obj.dict().get(field, default)
        if hasattr(obj, field):
            return getattr(obj, field)
        if isinstance(obj, dict):
            return obj.get(field, default)
        return default

    def _extract_width(self, node: Any) -> int:
        props = self._extract_field(node, 'props', {})
        if hasattr(props, 'model_dump'):
            props = props.model_dump()
        elif hasattr(props, 'dict'):
            props = props.dict()
        if isinstance(props, dict):
            return props.get('bitwidth', self.default_width)
        return self.default_width

    def _node_sort_key(self, nid: str):
        node = self.node_pool.get(nid)
        explicit_idx = self._extract_field(node, 'branch_idx', None)
        if explicit_idx is not None:
            return (0, int(explicit_idx))
        explicit_idx = self._extract_field(node, 'port_idx', None)
        if explicit_idx is not None:
            return (0, int(explicit_idx))
        return (1, self._natural_sort_key(nid))

    @staticmethod
    def _natural_sort_key(s: str):
        return [int(text) if text.isdigit() else text.lower()
                for text in re.split('([0-9]+)', str(s))]