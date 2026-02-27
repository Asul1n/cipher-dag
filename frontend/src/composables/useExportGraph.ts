import type { GraphSnapshot } from "@/stores/useSnapshotStore";
import type { WorkflowNode, NodeProps } from "@/types/node-props"
import type { AlgorithmConfig } from "@/types/project";
import type { PortConfig } from "@/config/nodePortSchema";
import { computed } from "vue"
import { useNodeStore } from "@/stores/useNodeStore"
import { useEdgeStore } from "@/stores/useEdgeStore"
import { useProjectStore } from "@/stores/useProjectStore";
import { generatePorts, resolvePortName } from "@/composables/portResolver"

// 导出节点的基本结构
export interface ExportNode extends Omit<WorkflowNode, 'data'> {
    name: string;      
    ports: PortConfig; 
    props?: NodeProps; 
}

// 导出边结构
export interface ExportEdge {
    source: string; // 格式: NODE_NAME_PORT_NAME 或 NODE_NAME
    target: string;
}


export interface BasicParams extends AlgorithmConfig {}

// 导出的完整图数据结构
export interface GraphData {
    basicParams: Record<string, any>;
    mode: string;
    modeParams: Record<string, any>;
    roundFunction: {
        nodes: ExportNode[];
        edges: ExportEdge[];
    };
    isLastRoundDifferent: boolean;
    lastRoundFunction: GraphSnapshot | null;
}


export function useExportGraph() {
    const nodeStore = useNodeStore()
    const edgeStore = useEdgeStore()
    const projectStore = useProjectStore()

    /* 每个节点的端口配置 */
    const nodePortMap = computed<Record<string, PortConfig>>(() => {
        const map: Record<string, PortConfig> = {}
        nodeStore.nodes.forEach(node => {
            map[node.id] = generatePorts(node) ?? { inputs: [], outputs: [] }
        })
        return map
    })

    const nodeNameMap = computed<Record<string, string>>(() => {
        const map: Record<string, string> = {}
        const typeCount: Record<string, number> = {}

        nodeStore.nodes.forEach(node => {
            const props = node.data.props;
            // 如果是变量节点且用户定义了 name，优先使用
            if ((node.type === "plain-var" || node.type === "key-var") && props.name) {
                map[node.id] = props.name;
            } else {
                // 普通节点按类型大写 + 编号 (例如 SBOX1, XOR1)
                const base = node.type.toUpperCase();
                typeCount[base] = (typeCount[base] || 0) + 1;
                map[node.id] = `${base}${typeCount[base]}`;
            }
        })
        return map
    })

    function exportGraph() {
        const nodes: ExportNode[] = nodeStore.nodes.map(n => {
            // 1. 获取业务名称和端口配置（确保它们不为 undefined）
            const nodeName = nodeNameMap.value[n.id] ?? `NODE_${n.id.slice(0, 6)}`;
            const nodePorts = nodePortMap.value[n.id] ?? { inputs: [], outputs: [] };

            // 2. 提取业务属性 (Props)
            const p = n.data.props;
            const cleanProps: NodeProps = {};
            
            // 仅根据类型提取必要的属性，避免把 Vue Flow 的内部 data 存入 props
            if (n.type === 'plainVar' || n.type === 'keyVar') {
                cleanProps.bitwidth = p.bitwidth;
                cleanProps.mode = p.mode;
            } else if (n.type === 'rotate') {
                cleanProps.direction = p.direction;
                cleanProps.offset = p.offset;
                cleanProps.bitwidth = p.bitwidth;
            } else if (n.type === 'constant') {
                cleanProps.value = p.value;
                cleanProps.bitwidth = p.bitwidth;
            }

            return {
                id: n.id,
                type: n.type,
                name: nodeName,
                position: { 
                    x: Math.round(n.position.x), // 取整，让 JSON 更美观
                    y: Math.round(n.position.y) 
                },
                ports: nodePorts,
                props: Object.keys(cleanProps).length > 0 ? cleanProps : undefined
            } as ExportNode;
        });

        // 这里的 buildEdges 逻辑使用 nodeNameMap.value
        const { exportEdges } = buildEdgesInternal();

        return {
            basicParams: projectStore.exportConfig,
            // mode: uiStore.selectedMode,
            // modeParams: uiStore.modeParams,
            roundFunction: {
                nodes,
                edges: exportEdges
            },
            // isLastRoundDifferent: analysisStore.isLastRoundDifferent,
            // lastRoundFunction: analysisStore.isLastRoundDifferent 
            //     ? analysisStore.lastRoundSnapshot 
            //     : null
        };
    }

    function buildEdgesInternal() {
        const names = nodeNameMap.value;
        const ports = nodePortMap.value;
        
        const exportEdges = edgeStore.edges.map(e => {
            const srcNode = nodeStore.nodes.find(n => n.id === e.source);
            const tgtNode = nodeStore.nodes.find(n => n.id === e.target);
            
            if (!srcNode || !tgtNode) return null;

            // 获取 handle 对应的真实端口名
            const srcPort = resolvePortName(srcNode, e.sourceHandle, ports[e.source], true);
            const tgtPort = resolvePortName(tgtNode, e.targetHandle, ports[e.target], false);

            return {
                source: srcPort ? `${names[e.source]}_${srcPort}` : names[e.source],
                target: tgtPort ? `${names[e.target]}_${tgtPort}` : names[e.target]
            };
        }).filter(Boolean) as any[];

        return { exportEdges };
    }

    return { exportGraph, nodePortMap, nodeNameMap };
}