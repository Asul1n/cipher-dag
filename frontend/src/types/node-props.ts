// 定义所有节点拥有的属性池
export interface NodeProps {
    name?: string;                  // 变量名，节点名
    bitwidth?: number;              // 位宽（通用）
    value?: string | number;        // 常量值 (ConstantNode)
    mode?: 'input' | 'output';      // 输入/输出模式（PlainVarNode)
    direction?: 'left' | 'right';   // 位移方向（RotateNode）
    offset?: number;                // 位移量（RotateNode）
}


// VueFlow 节点的数据载体 (Data 字段)
export interface WorkflowNodeData {
    label: string;          // 显示文本
    type: string;           // 对应组件类型
    props: NodeProps;       // 业务属性
    icon?: string;          // 节点图标
    ports?: {               // 端口配置
        inputs?: string[];
        outputs?: string[];
    };
}

// 完整的节点接口
export interface WorkflowNode {
    id: string;
    type: string;
    position: { x: number; y: number };
    data: WorkflowNodeData;
}
