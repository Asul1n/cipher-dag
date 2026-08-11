// stores/useSnapshotStore.ts
import { defineStore } from 'pinia'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

export interface GraphSnapshot {
    id: string
    name: string
    graph: CanonicalRoundFunction   // 规范格式
    timestamp: string
}

export const useSnapshotStore = defineStore('snapshot', {
    state: () => ({
        savedSnapshots: {} as Record<string, GraphSnapshot>,
    }),

    persist: {
        key: 'analysis-snapshots'
    },

    actions: {
        saveSnapshot(name: string, snapshot: GraphSnapshot) {
            this.savedSnapshots[name] = {
                ...snapshot,
                timestamp: new Date().toLocaleString()
            }
        },
        renameSnapshot(oldName: string, newName: string) {
            if (this.savedSnapshots[oldName]) {
                this.savedSnapshots[newName] = this.savedSnapshots[oldName]
                delete this.savedSnapshots[oldName]
            }
        },
        deleteSnapshot(id: string) {
            delete this.savedSnapshots[id]
        },
        getSnapshotList() {
            return Object.values(this.savedSnapshots).sort((a, b) =>
                new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
            )
        }
    }
})
