import {defineStore} from 'pinia'

export const useAnalysisStore = defineStore('analysisStore', {
    state: () => ({
        autoParams: {
            maxWeight: 128,
            limit: 10,            // 返回上限：仅「所有路径」(all_sat) 模式生效
            strategy: 'linear',   // 权重搜索策略：'linear' 线性扫描 | 'binary' 二分搜索
            searchMode: 'best',
            analysisType: 'diff'
        },
        fixedParams: {
            analysisType: 'diff',
            searchDepth: 8,
            threshold: '2^-32',
            inputDiff: '0x0001',
            outputDiff: '0x1000',
            // 固定哪端：'input' 只固定输入 | 'output' 只固定输出 | 'both' 两端都固定
            fixedSide: 'both' as 'input' | 'output' | 'both',
            // 搜索策略：'enumerate' 枚举从该输入出发的所有轨迹（不按权重排序）
            //          'optimal'   只求该输入下的最小权重（更快，仅返回 1 条）
            fixedStrategy: 'enumerate' as 'enumerate' | 'optimal',
            // 权重阈值：只列 weight ≤ 该值的路径。0 = 不限（只给最好的 N 条）
            // 仅「只固定一端 + 枚举」时生效
            weightThreshold: 0,
            maxActiveSBoxes: 40,
            sparsityConstraint: 'all',
            ignoreConflicts: false
        },
        constraintParams: {
            targetRound: 4,
            inputPattern: '',
            searchDirection: 'both',
            hammingWeight: 4,
            diffType: 'diff'
        },

        // 新增：求解器配置
        solverConfig: {
            engine: 'stp' as 'stp' | 'milp',
            objective: 'max_probability' as 'max_probability' | 'min_active_sbox',
            timeout: 300,
            gap: 0.01,
            exportModel: false
        },

        lastResult: null as any | null,
        isAnalyzing: false as boolean,
    }),

    persist: true,

    getters: {
        // 获取当前配置的摘要
        configSummary: (state) => {
            return `Auto: ${state.autoParams.searchMode}, Engine: ${state.solverConfig.engine}`
        }
    },

    actions: {
        setResult(data: any) {
            this.lastResult = data;
        },

        clearResult() {
            this.lastResult = null;
        },

        // 新增：切换求解引擎
        setEngine(engine: 'stp' | 'milp') {
            this.solverConfig.engine = engine;
        },

        // 新增：设置优化目标
        setObjective(objective: 'max_probability' | 'min_active_sbox') {
            this.solverConfig.objective = objective;
        },

        // 新增：更新求解器配置
        updateSolverConfig(config: Partial<typeof this.solverConfig>) {
            this.solverConfig = { ...this.solverConfig, ...config };
        },

        async submitTask(mode: 'auto' | 'fixed' | 'constraint') {
            // 在 Option Store 中，通过 this 访问 state
            const paramsMap = {
                auto: this.autoParams,
                fixed: this.fixedParams,
                constraint: this.constraintParams
            }

            const payload = {
                mode,
                params: paramsMap[mode],
                solverConfig: this.solverConfig  // 注入求解器配置
            }

            console.log('🚀 正在提交分析任务:', payload)

            // 模拟后端 API 调用
            // const res = await api.post('/analysis/start', payload)

            return payload
        },

        // 如果需要重置某个模式的参数，也可以写在这里
        resetParams(mode: 'auto' | 'fixed' | 'constraint') {
        // 逻辑处理...
        }
    }
})