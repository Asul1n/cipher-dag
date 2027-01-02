import type { WorkflowNode, NodeBusinessProps } from "@/types/node-props"
import type { AlgorithmConfig } from "@/types/project";
import type { PortConfig } from "@/config/nodePortSchema";
import { computed } from "vue"
import { ElMessage } from "element-plus";
import { useNodeStore } from "@/stores/useNodeStore"
import { useEdgeStore } from "@/stores/useEdgeStore"
import { useX6Graph } from '@/hooks/useX6Graph'
import { useProjectStore } from "@/stores/useProjectStore";
import { useAnalysisStore } from "@/stores/useAnalysisStore";
import { useRoundScheduleStore } from "@/stores/useRoundScheduleStore";
import { libraryGraphToAnalysisGraph, type AnalysisGraph } from "@/utils/libraryGraphConverter";
import { expandRoundSchedule } from "./roundScheduleExport"
import { generatePorts, resolvePortName } from "@/composables/portResolver"

// 导出节点的基本结构
export interface ExportNode extends Omit<WorkflowNode, 'data'> {
    name: string;      
    ports: PortConfig; 
    props?: NodeBusinessProps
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
    roundFunctions?: AnalysisGraph[];
    roundCycle?: number[];
    isLastRoundDifferent: boolean;
    lastRoundFunction?: AnalysisGraph | null;
}


export function useExportGraph() {
    const nodeStore = useNodeStore()
    const edgeStore = useEdgeStore()
    const projectStore = useProjectStore()
    const analysisStore = useAnalysisStore()
    const { graph } = useX6Graph()

    /* 每个节点的端口配置 */
    const nodePortMap = computed<Record<string, PortConfig>>(() => {
        const map: Record<string, PortConfig> = {}
        nodeStore.nodes.forEach(node => {
            map[node.id] = generatePorts(node) ?? { inputs: [], outputs: [] }
        })
        return map
    })

    // const nodeNameMap = computed(() => {
    //     const map: Record<string, string> = {};
    //     // 获取当前画布上所有的节点实例
    //     const x6Graph = graph.value 
    //     if (!x6Graph) return map

    //     const allNodes = x6Graph.getNodes()
        
    //     allNodes.forEach(node => {
    //         const data = node.getData();
    //         // 1. 优先取用户在面板改的名字 (data.name)
    //         // 2. 其次取节点初始化的名字 (node.name - 如果你有定义)
    //         // 3. 最后保底用 ID
    //         map[node.id] = data.name || node.id;
    //     });
    //     return map;
    // });

    const nodeNameMap = computed(() => {
        const map: Record<string, string> = {};
        // 直接遍历响应式的 Pinia Store，而不是非响应式的 X6 实例列表
        nodeStore.nodes.forEach(node => {
            map[node.id] = node.data?.name || node.id;
        });
        return map;
    });

    function exportAnfGraph(graph: any) {
        if (!graph) return { nodes: [], variables: [] };

        // 1. 获取 ID 到 实时名称 的映射
        // 注意：确保你的 nodeNameMap 逻辑是读取 node.getData().name
        const names = nodeNameMap.value;
        
        // 2. 直接从 graph 获取当前所有节点（确保数据是最新的）
        const activeNodes = graph.getNodes();
        const finalNodes = activeNodes.map((x6Node: any) => {
            const id = x6Node.id;
            const data = x6Node.getData() || {}; // 获取实时修改后的 data
            
            // 获取输入连线，直接从 graph 查，不依赖 edgeStore 提高准确性
            const incomingEdges = graph.getIncomingEdges(x6Node) || [];
            
            const inputIds = incomingEdges.map((edge: any) => {
                // 直接取源节点的 ID，确保唯一性
                return edge.getSourceCellId(); 
            });

            // 构造传给后端的节点对象
            return {
                id: String(id),
                name: String(data.name || names[id] || id),
                // 确保 type 不带 cipher- 前缀，且是小写字符串
                type: String(x6Node.shape.replace('cipher-', '')).toLowerCase(),
                props: {
                    // 1. 基础属性保底
                    mode: String(data.mode || 'input'),
                    value: String(data.value || '0'),
                    bitwidth: Number(data.bitwidth || 8),
                    // 2. 混入其他 data 属性，但排除掉可能干扰后端的 undefined
                    ...Object.fromEntries(
                        Object.entries(data).filter(([_, v]) => v !== undefined)
                    )
                },
                inputNames: inputIds
            };
        });

        // 3. 提取变量：这是后端 SymPy 建立符号表的基础
        const variables = finalNodes
            .filter((n: any) => 
                (n.type === 'plain-var' || n.type === 'key-var') && 
                n.props.mode === 'input'
            )
            .map((n: any) => n.name);

        console.log("🚀 ANF 导出载荷 (ID 模式):", { 
            nodes: finalNodes, 
            variables: Array.from(new Set(variables)) 
        });

        return {
            nodes: finalNodes,
            variables: Array.from(new Set(variables)) // 去重
        };
    }

    function exportGraph() {
        const x6Graph = graph.value;
        if (!x6Graph) return null;

        const names = nodeNameMap.value;
        const allPorts = nodePortMap.value;
        const activeNodes = x6Graph.getNodes();

        // // --- 1. 数量与类型约束检查 ---
        // const expectedBranch = projectStore.config.branchNum;

        // // 辅助函数：深度提取 mode 和 type
        // const getNodeMode = (node: any) => {
        //     const data = node.getData() || {};
        //     // 优先级：props.mode > 根目录 mode
        //     return data.props?.mode || data.mode;
        // };

        // const isPlainVar = (node: any) => {
        //     // 兼容多种 shape 命名格式
        //     const shape = node.shape || '';
        //     return shape.includes('plain-var');
        // };

        // // 过滤输入节点
        // const inputNodes = activeNodes.filter(n => {
        //     return isPlainVar(n) && getNodeMode(n) === 'input';
        // });

        // // 过滤输出节点
        // const outputNodes = activeNodes.filter(n => {
        //     return isPlainVar(n) && getNodeMode(n) === 'output';
        // });

        // // 调试日志：看看到底哪个环节断了
        // console.log('期望分支数:', expectedBranch);
        // console.log('识别到的 Input 节点数:', inputNodes.length);
        // console.log('识别到的 Output 节点数:', outputNodes.length);

        // if (inputNodes.length !== expectedBranch || outputNodes.length !== expectedBranch) {
        //     ElMessage.error({
        //         message: `轮函数结构校验失败：需 ${expectedBranch}路输入/${expectedBranch}路输出。当前识别到：输入 ${inputNodes.length}，输出 ${outputNodes.length}。`,
        //         duration: 5000
        //     });
        //     return null; 
        // }


        // --- 2. 名称与 ID 映射准备 ---
        // 强制从最新的 nodeStore 获取名称，确保 PropertyPanel 的修改已同步
        const nameSet = new Set<string>();
        let hasDuplicate = false;

        nodeStore.nodes.forEach(n => {
            const finalName = n.data?.name || n.id;
            if (nameSet.has(finalName)) {
                hasDuplicate = true;
            }
            nameSet.add(finalName);
            names[n.id] = finalName;
        });

        if (hasDuplicate) {
            ElMessage.warning("检测到重名组件，这可能导致后端解析冲突，请确保每个组件名称唯一。");
            // 如果想强制禁止重名导出，可以在这里 return null;
        }


        // 1. 导出节点列表：转换为后端理解的算子结构
        const nodes = activeNodes.map(x6Node => {
            const id = x6Node.id;
            const data = x6Node.getData() || {};
            const type = x6Node.shape.replace('cipher-', '').toLowerCase();
            
            return {
                id: id,
                name: names[x6Node.id], // 使用用户自定义名称
                type: type,
                ports: allPorts[id] || { inputs: [], outputs: [] },
                // 业务属性：差分分析的核心参数
                props: {
                    bitwidth: Number(data.bitwidth || 8),
                    // 针对不同节点类型的特定参数
                    ...(type === 'rotate' && { 
                        offset: Number(data.offset || 0), 
                        direction: data.direction 
                    }),
                    ...(type === 'constant' && { value: data.value }),
                    ...(type === 'sbox' && { sbox_content: data.sbox_content }), // 如果有S盒数据
                    // ...data // 其他混入属性
                }
            };
        });

        // 2. 导出边列表：建立逻辑连接
        const edges = x6Graph.getEdges().map(edge => {
            const sourceId = edge.getSourceCellId();
            const targetId = edge.getTargetCellId();
            
            // 获取端口信息，用于区分多输入算子（如减法或非对称运算）
            const sourceHandle = edge.getSourcePortId();
            const targetHandle = edge.getTargetPortId();

            return {
                source: names[sourceId],
                source_port: sourceHandle, 
                target: names[targetId],
                target_port: targetHandle
            };
        });

        const config = projectStore.exportConfig;

        // 现有画布导出 → 单轮 roundFunction（后端必填，始终保留）
        const roundFunction = { nodes, edges };

        // --- 多轮函数调度导出（可选）---
        const schedule = useRoundScheduleStore();

        let roundFunctions: ReturnType<typeof libraryGraphToAnalysisGraph>[] | undefined
        let roundCycle: number[] | undefined
        let isLastRoundDifferent = false
        let lastRoundFunction: ReturnType<typeof libraryGraphToAnalysisGraph> | null = null

        if (schedule.enabled && schedule.slots.length) {
            const expanded = expandRoundSchedule(
                schedule.slots,
                schedule.useLastRound,
                schedule.lastRound,
                (s) => {
                    if (s.source === 'canvas') return roundFunction as AnalysisGraph
                    return s.graph ? libraryGraphToAnalysisGraph(s.graph) : null
                },
            )
            if (!expanded) {
                ElMessage.error('轮函数调度导出失败：请检查每个槽位是否已选择轮函数')
                return null
            }
            roundFunctions = expanded.roundFunctions
            roundCycle = expanded.roundCycle
            isLastRoundDifferent = expanded.isLastRoundDifferent
            lastRoundFunction = expanded.lastRoundFunction
        }

        return {
            // 对应后端的 basicParams 字段
            basicParams: {
                algorithmName: config.algorithmName,
                blockSize: config.blockSize,
                branchNum: config.branchNum,
                roundNum: config.roundNum,
                note: config.note || '',
                roundFunction: "Generated from graph"
            },

            // 对应后端的 roundFunction 字段（始终保留）
            roundFunction,

            ...(roundFunctions !== undefined ? { roundFunctions, roundCycle } : {}),
            isLastRoundDifferent,
            ...(lastRoundFunction ? { lastRoundFunction } : {}),

            mode: 'auto',
            modeParams: {
                fixed: analysisStore.fixedParams,
                auto: analysisStore.autoParams,
                constraint: analysisStore.constraintParams
            },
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
            const srcPorts = ports[e.source] ?? { inputs: [], outputs: [] };
            const tgtPorts = ports[e.target] ?? { inputs: [], outputs: [] };
            const srcPort = resolvePortName(srcNode, e.sourceHandle, srcPorts, true);
            const tgtPort = resolvePortName(tgtNode, e.targetHandle, tgtPorts, false);

            return {
                source: srcPort ? `${names[e.source]}_${srcPort}` : names[e.source],
                target: tgtPort ? `${names[e.target]}_${tgtPort}` : names[e.target]
            };
        }).filter(Boolean) as any[];

        return { exportEdges };
    }

    return { exportGraph, exportAnfGraph, nodePortMap, nodeNameMap };
}