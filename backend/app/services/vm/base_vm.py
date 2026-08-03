import re
from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseVariableManager(ABC):
    """
    变量管理基类。
    
    负责维护变量名称与线性索引之间的双向映射。在构建数学模型（如 SAT, MILP）时，
    该类确保所有离散的节点都能被分配一个唯一的、连续的整数编号。
    """
    def __init__(self):
        # 顺序存储所有变量名的列表。列表的下标即为变量的全局索引。
        self.vars: List[str] = [] 
        
        # 快速查询字典，用于从节点名称 (NodeID) 获取其对应的变量索引 (VarIndex)。
        self.node_to_idx: Dict[str, int] = {} 

    def _natural_sort_key(self, s: str):
        """
        自然排序算法实现。
        
        标准的字符串排序会将 'x10' 排在 'x2' 之前，而自然排序会将其拆分为数字和字符，
        确保 'x2' < 'x10'，符合人类的物理逻辑直觉。
        
        @param s: 需要进行排序计算的原始字符串。
        @return:  返回一个由字符串段和整数段组成的列表，用于 sort 函数的比较。
        """
        # 使用正则表达式根据数字进行切分，并将数字部分转换为 int
        return [int(text) if text.isdigit() else text.lower() 
                for text in re.split('([0-9]+)', str(s))]

    @abstractmethod
    def build_variable_pool(self, nodes: List[Any], **kwargs):
        """
        抽象方法：根据不同的分析模式构建变量池。
        
        子类需实现具体的收集逻辑，例如在差分分析中收集差分变量 [dx, dk]，
        或在布尔分析中收集基础变量 [x, k, alpha]。
        
        @param nodes:  来自计算图解析器的节点对象列表。
        @param kwargs: 扩展参数，如预留变量的数量等。
        """
        pass

    def get_idx(self, name: str) -> int:
        """
        获取指定变量名的索引。
        
        @param name: 变量或节点的名称字符串。
        @return:     返回该变量对应的整数索引；若变量不存在，则返回 -1。
        """
        return self.node_to_idx.get(name, -1)

    def get_var_name(self, idx: int) -> str:
        """
        根据索引回查变量名。
        
        通常用于将求解器的结果（如变量索引 42 为真）翻译回可读的变量名。
        
        @param idx: 变量的整数索引。
        @return:    返回对应的变量名字符串；若索引越界，则返回 None。
        """
        return self.vars[idx] if idx < len(self.vars) else None