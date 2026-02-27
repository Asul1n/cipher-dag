import {defineStore} from 'pinia'
import type {AlgorithmConfig} from '@/types/project'

export const useProjectStore = defineStore('project', {
    state: () => ({
        config: {
            algorithmName: 'LEA',
            blockSize: 128,
            branchNum: 4,
            roundNum: 5,
            note: ''
        } as AlgorithmConfig
    }),

    persist: true, // 插件会自动处理所有 state 的持久化

    getters: {
        // 自动计算单路位宽
        setBranchBitwidth(state) {
            const bw = Math.floor(state.config.blockSize / state.config.branchNum)
            return isNaN(bw) || bw <= 0 ? 8 : bw
        },

        exportConfig(state): AlgorithmConfig {
            // 返回 state.config 的克隆副本，确保导出数据的纯净性
            return {
                algorithmName: state.config.algorithmName,
                blockSize: state.config.blockSize,
                branchNum: state.config.branchNum,
                roundNum: state.config.roundNum,
                note: state.config.note
            }
        }
    },

    actions: {
        updateConfig(newConfig: Partial<typeof this.config>) {
            Object.assign(this.config, newConfig)
        }
    }
})