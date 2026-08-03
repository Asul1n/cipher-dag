import {defineStore} from 'pinia'

export const useAnalysisStore = defineStore('analysisStore', {
    state: () => ({
        autoParams: {
            maxWeight: 128,
            searchMode: 'best'
        },
        fixedParams: {
            analysisType: 'diff',
            searchDepth: 8,
            threshold: '2^-32',
            inputDiff: '0x0001',
            outputDiff: '0x1000',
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

        lastResult: null as any | null, 
        isAnalyzing: false as boolean,
    }),

    persist: true,

    getters: {
        // 获取当前配置的摘要
        configSummary: (state) => {
            return `Auto: ${state.autoParams.searchMode}, Fixed Depth: ${state.fixedParams.searchDepth}`
        }
    },

    actions: {
        setResult(data: any) {
            this.lastResult = data;
        },

        clearResult() {
            this.lastResult = null;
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
                params: paramsMap[mode]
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