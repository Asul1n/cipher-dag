// src/composables/useBasicParamsForm.ts

import { reactive, ref, computed } from 'vue';
import type { ElForm, FormRules } from 'element-plus';
import { ElMessage } from 'element-plus';
import { useProjectStore } from '@/stores/useProjectStore';
import type { AlgorithmConfig } from '@/types/project';
import { useNodeStore } from '@/stores/useNodeStore';

/**
 * 组合式函数：用于管理分组算法基本参数的表单逻辑
 */
export function useBasicParamsForm() {
    const projectStore = useProjectStore();
    const nodeStore = useNodeStore();
    const formRef = ref<InstanceType<typeof ElForm> | null>(null);

    // 1. 本地拷贝 (local): 初始化时从 projectStore.config 拷贝
    // 使用 reactive 保持与表单的双向绑定
    const local = reactive<AlgorithmConfig>({
        algorithmName: projectStore.config.algorithmName,
        blockSize: projectStore.config.blockSize,
        branchNum: projectStore.config.branchNum,
        roundNum: projectStore.config.roundNum,
        note: projectStore.config.note,
    });

    // 2. 校验规则 (rules)
    // 注意：prop 名称必须与 local 中的 key 完全对应
    const rules: FormRules = {
        algorithmName: [
            { required: true, message: '请输入算法名称', trigger: 'blur' },
            { min: 2, message: '算法名称过短', trigger: 'blur' },
        ],
        blockSize: [
            { required: true, message: '请输入分组长度', trigger: 'blur' },
            { type: 'number', min: 1, message: '分组长度必须为正整数', trigger: 'blur' }
        ],
        branchNum: [
            { required: true, message: '请输入分支数', trigger: 'blur' },
            { type: 'number', min: 1, message: '分支数必须为正整数', trigger: 'blur' }
        ],
        roundNum: [
            { required: true, message: '请输入默认轮数', trigger: 'blur' },
            { type: 'number', min: 0, message: '轮数须为非负整数', trigger: 'blur' }
        ],
    };

    // 记录上次已提示的字长，避免对名称/轮数等无位宽变化的输入反复弹提示
    let lastNotifiedBitwidth: number | null = null;
    let notifyTimer: ReturnType<typeof setTimeout> | null = null;

    function notifyConfigApplied() {
        const bw = projectStore.setBranchBitwidth;
        if (lastNotifiedBitwidth === bw) return;
        lastNotifiedBitwidth = bw;
        if (notifyTimer) clearTimeout(notifyTimer);
        notifyTimer = setTimeout(() => {
            ElMessage.success(`配置已生效：单路位宽 ${bw} bits，新节点将默认使用该位宽`);
        }, 400);
    }

    // 3. 同步到 Pinia store
    function syncToStore() {
        projectStore.updateConfig({ ...local });

        // 计算新的单路位宽
        const newBitwidth = projectStore.setBranchBitwidth;

        // 遍历所有节点，同步位宽
        nodeStore.nodes.forEach(node => {
            if (node.data && 'bitwidth' in node.data) {
                nodeStore.updateNodeData(node.id, { bitwidth: newBitwidth });
            }
        });

        // 字长变化时提示配置已生效
        notifyConfigApplied();
    }

    // 4. 重置 (从 Store 恢复到当前持久化状态)
    function onReset() {
            Object.assign(local, projectStore.config);
    }

    // 5. 示例填充
    function fillExample() {
            const example: AlgorithmConfig = {
                algorithmName: 'LEA',
                blockSize: 128,
                branchNum: 4,
                roundNum: 24,
                note: 'LEA 标准参数示例',
            };
            
            Object.assign(local, example);
            syncToStore();
    }

    return {
            formRef,
            local,
            rules,
            syncToStore,
            onReset,
            fillExample,
            store: projectStore, // 暴露给组件使用
    };
}