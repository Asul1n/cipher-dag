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
    const type = node.data.type

    if (type == 'plain-var') {
        const mode = node.data.props?.mode || 'output';

        return {
            inputs: mode === 'input' ? ["output"] : [],
            outputs: mode === 'output' ? ["input"] : [],
        };
    }

    if (type === "key-var" || type === "constant") {
        // keyVar 和 constant: 始终只作为输出节点（数据源）
        return {
            inputs: [],
            outputs: ["output"],
        };
    }

    const inputs  = node.data.ports?.inputs || []
    const outputs = node.data.ports?.outputs || []

    // ---- 遵循统一规范：input1 / output3 等 ----
    const makeIn = (i: number) => `input${i + 1}`
    const makeOut = (i: number) => `output${i + 1}`

    return {
        inputs: inputs.map((_: any, i: number) => makeIn(i)),
        outputs: outputs.map((_: any, i: number) => makeOut(i)),
    }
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
): string {
    const oldPorts = isSource ? node.data.ports.outputs : node.data.ports.inputs
    const newPorts = isSource ? portMap.outputs : portMap.inputs

    if (node.type === "plainVar" || node.type === "keyVar" || node.type === "constant") {
        // 由于上面 generatePorts 确保了只有一个端口，直接返回它
        const ports = isSource ? portMap.outputs : portMap.inputs;
        return ports.length === 1 ? ports[0] : undefined; 
    }

    // 无 handle → 如果单端口则直给
    if (!rawHandle) return newPorts.length === 1 ? newPorts[0] : undefined

    // 旧端口名直接匹配
    let idx = oldPorts.indexOf(rawHandle)
    if (idx !== -1) return newPorts[idx]

    // handle 前缀带 nodeId
    const stripped = rawHandle.replace(new RegExp(`^${node.id}[-_.:]?`), "")
    idx = oldPorts.indexOf(stripped)
    if (idx !== -1) return newPorts[idx]

    // fallback
    return newPorts.length === 1 ? newPorts[0] : undefined
}