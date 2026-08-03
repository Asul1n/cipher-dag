import { nodePortSchema, type PortSpec, type PortPattern, type PortAlias, type PortFactory, type PortConfig } from "@/config/nodePortSchema"

/**
 * 数字格式化辅助函数：支持前导零填充
 * @param n 当前数字
 * @param width 目标总宽度
 */
function padNumber(n: number, width?: number) {
    if (!width || width <= 0) return String(n)
    return String(n).padStart(width, '0')
}

/**
 * 核心递归解析函数：将抽象的 PortSpec 展开为具体的端口名称数组
 * @param spec 端口规格定义
 * @param props 节点的实时属性
 * @param seenAliases 已访问过的别名集合（用于检测并防止无限递归循环）
 */
function expandSpec(spec: PortSpec, props?: Record<string, any>, seenAliases = new Set<string>()): string[] {
    if (!spec) return []
  
    // 处理数组情况：递归展开每一项并扁平化结果
    if (Array.isArray(spec)) {
        return spec.flatMap(s => expandSpec(s as PortSpec, props, seenAliases))
    }

    // 处理工厂函数：执行函数并提取其返回的输入输出
    if (typeof spec === 'function') {
        const result = (spec as PortFactory)(props)
        // 注意：此处直接合并了 inputs 和 outputs，通常用于简易展开场景
        return [
            ...expandSpec(result.inputs as PortSpec, props, seenAliases),
            ...expandSpec(result.outputs as PortSpec, props, seenAliases)
        ];
    }

    // 处理固定字符串：直接返回
    if (typeof spec === 'string') {
        return [spec]
    }

    // --- 处理对象配置 (Object Cases) ---

    // 情况 A: 处理 Pattern 模式（例如 input1, input2...）
    if ((spec as PortPattern).pattern && (spec as PortPattern).count !== undefined) {
        const p = spec as PortPattern
        const start = p.startIndex ?? 1
        const pad = p.pad ?? 0
        const arr: string[] = []
        for (let i = 0; i < p.count; i++) {
        arr.push(`${p.pattern}${padNumber(start + i, pad)}`)
        }
        return arr
    }

    // 情况 B: 处理 Alias 引用（复用其他节点的配置）
    if ((spec as PortAlias).aliasOf) {
        const alias = (spec as PortAlias).aliasOf
        // 循环引用保护：如果已经处理过该别名，直接跳过，防止内存溢出
        if (seenAliases.has(alias)) return [] 
        seenAliases.add(alias)
        
        const aliased = nodePortSchema[alias]
        if (!aliased) return []

        // 别名指向的可能是配置对象，也可能是工厂函数，需分别处理并递归展开
        if (typeof aliased === 'function') {
        const expanded = (aliased as any)(props)
        return [
            ...expandSpec(expanded.inputs ?? [], props, seenAliases), 
            ...expandSpec(expanded.outputs ?? [], props, seenAliases)
        ]
        } else {
        return [
            ...expandSpec((aliased as any).inputs ?? [], props, seenAliases), 
            ...expandSpec((aliased as any).outputs ?? [], props, seenAliases)
        ]
        }
    }

    return []
}

/**
 * 根据节点类型和实时属性生成完整的端口配置
 */
export function generatePorts(node: any): PortConfig {
    const type = (node.data?.type || node.type || '').replace('cipher-', '').toLowerCase();

    // 1. 处理变量和常量 (数据源/汇)
    if (['plain-var', 'key-var', 'constant'].includes(type)) {
        const mode = node.data?.props?.mode || node.data?.mode;
        if (mode === 'input' || type === 'key-var' || type === 'constant') {
            return { inputs: [], outputs: ['out'] };
        }
        return { inputs: ['in'], outputs: [] };
    }

    // 2. 处理算子节点 (XOR, ADD, SUB, etc.)
    // 优先从 node.data.ports 取，如果没有，根据类型给定标准端口
    const dataPorts = node.data?.ports;
    
    if (['xor', 'add', 'sub'].includes(type)) {
        return {
            inputs: dataPorts?.inputs?.length ? dataPorts.inputs : ['in-l', 'in-r'],
            outputs: dataPorts?.outputs?.length ? dataPorts.outputs : ['out']
        };
    }

    if (type === 'sbox' || type === 'rotate') {
        return {
            inputs: dataPorts?.inputs?.length ? dataPorts.inputs : ['in'],
            outputs: dataPorts?.outputs?.length ? dataPorts.outputs : ['out']
        };
    }

    return {
        inputs: dataPorts?.inputs || [],
        outputs: dataPorts?.outputs || []
    };
}

/**
 * 解析端口的具体名称
 * @param node 节点对象
 * @param handleId Vue Flow 传入的 handle 标识符
 * @param config 预先生成的端口配置
 * @param isSource 是否为源端口（输出端口）
 */
export function resolvePortName(
    node: any,
    rawHandle: string | null | undefined,
    portMap: PortConfig,
    isSource: boolean
): string | undefined {
    // 统一类型判断名称
    const type = node.data.type || node.type;
    const isVariable = ['plain-var', 'key-var', 'constant'].includes(type);

    if (isVariable) {
        const ports = isSource ? portMap.outputs : portMap.inputs;
        return ports[0]; // 变量节点通常只有一个有效端口
    }

    // 获取原始定义的端口列表用于查找索引
    const originalPorts = isSource ? (node.data.ports?.outputs || []) : (node.data.ports?.inputs || []);
    const targetPorts = isSource ? portMap.outputs : portMap.inputs;

    if (!rawHandle) return targetPorts[0];

    // 清洗 handle 字符串（移除可能的 nodeId 前缀）
    const strippedHandle = rawHandle.replace(new RegExp(`^${node.id}[-_.:]?`), "");

    // 查找索引并映射
    const idx = originalPorts.indexOf(strippedHandle);
    
    // 如果找到了对应的索引，返回标准化后的名称 (input1, input2...)
    if (idx !== -1 && targetPorts[idx]) {
        return targetPorts[idx];
    }

    return targetPorts[0]; // Fallback
}