/** 基础端口列表：最简单的定义方式，直接列出所有端口名称 */
export type PortList = string[];

/** * 模式化端口：用于批量生成具有规律名称的端口 
 * @example { pattern: "in", count: 3 } => ["in1", "in2", "in3"]
 */
export type PortPattern = {
    pattern: string;        // 端口名称前缀，例如 "input"
    count: number;          // 生成数量
    startIndex?: number;    // 起始数字索引，默认为 1
    pad?: number;           // 数字填充位数，例如 pad: 2 会生成 "01", "02"
};

/** * 端口别名：引用其他已定义的节点端口配置，实现配置复用
 */
export type PortAlias = {
    aliasOf: string;    // 目标节点类型的名称
}

/** * 动态工厂函数：根据节点运行时的属性（props）动态计算端口列表
 * @param props 节点实例的配置参数
 */
export type PortFactory = (props?: Record<string, any>) => { 
    inputs: PortList | PortPattern; 
    outputs: PortList | PortPattern; 
};

/** 端口规格：允许单一配置或多种配置的组合数组 */
export type PortSpec = string | PortList | PortPattern | PortAlias | PortFactory;

/** 节点端口配置项：定义一个节点完整的输入和输出规格 */
export type NodePortSchemaItem = {
    inputs?: PortSpec | PortSpec[];     // 输入端口定义
    outputs?: PortSpec | PortSpec[];  
}

/** * 全局节点端口图谱：
 * 键为节点类型标识符，值为静态配置对象或动态构造函数
 */
export type NodePortSchema = Record<
    string, 
    NodePortSchemaItem | ((props?: any) => NodePortSchemaItem)
>;

/** * 节点端口配置实例
 */
export const nodePortSchema: NodePortSchema = {
    // 场景 1: 静态列表 - 适用于端口完全固定的节点
    Sbox: {
        inputs: ["S_in"],
        outputs: ["S_out"]
    },

    // 场景 2: 规律生成 - 适用于多通道但命名一致的节点
    Shift: {
        inputs: { pattern: "input", count: 4 },
        outputs: { pattern: "output", count: 4 }
    },

    // 场景 3: 引用复用 - 减少重复定义，保持单源真理 (SSOT)
    MyShiftAlias: { 
        inputs: [{ aliasOf: "Shift" }], 
        outputs: [{ aliasOf: "Shift" }] 
    },

    // 场景 4: 动态计算 - 端口数量随 UI 配置（如宽度、位宽）实时变化
    NarrowBlock: (props?: any) => {
        const n = props?.numPorts ?? 2;
        return {
        inputs: { pattern: "in", count: n },
        outputs: { pattern: "out", count: n }
        };
    },

    // 场景 5: 混合定义 - 固定端口与动态模式组合使用
    Xor: {
        inputs: ["XOR_input1", "XOR_input2"],
        outputs: ["XOR_output"]
    }
};

export interface PortConfig {
    inputs: string[];
    outputs: string[];
}