// node-props.ts

/**
 * 业务属性池：存储在 X6 Node 的 data 字段中
 */
export interface NodeBusinessProps {
    name?: string;                  // 变量名/节点名
    bitwidth?: number;              // 位宽
    value?: string | number;        // 常量值
    mode?: 'input' | 'output';      // 输入/输出模式
    direction?: 'left' | 'right';   // 旋转方向
    offset?: number;                // 偏移量
    // S-box 相关属性
    sboxType?: 'preset' | 'custom'; // S盒类型
    presetName?: string;            // 预设名称
    customTable?: number[];         // 自定义置换表
    validationStatus?: {            // 验证状态
        valid: boolean;
        errors: string[];
        warnings?: string[];
    } | null;
}

/** 端口定义结构 */
export interface NodePortsConfig {
    inputs: string[];
    outputs: string[];
}

/** 注册表项：结合了业务、展示和结构配置 */
export interface NodeRegistryItem {
    type: string;
    shape: string;
    label: string;
    category: 'input' | 'key' | 'linear' | 'nonlinear' | 'constant';
    icon?: string;
    vueRender: any;
    ports: NodePortsConfig;      // 显式保留端口定义
    defaultData: NodeBusinessProps; // 初始业务数据
}

/** Store 节点快照结构 */
export interface WorkflowNode {
    id: string;
    type: string;
    shape: string;
    x: number,
    y: number,
    data: NodeBusinessProps; // 扁平化数据
}