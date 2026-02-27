// stores/useSnapshotStore.ts
import { defineStore } from 'pinia'

export interface GraphSnapshot {
    id: string;          // 唯一标识
    name: string;        // 用户命名的名称
    nodes: any[];        // 节点数据
    edges: any[];        // 边数据
    viewport?: any;      // 画布视角（缩放和偏移）
    timestamp: string;   // 保存时间
}

export const useSnapshotStore = defineStore('snapshot', {
    state: () => ({
        // 使用对象存储，方便通过 ID 查找
        savedSnapshots: {} as Record<string, GraphSnapshot>,
    }),

    persist: {
        key: 'analysis-snapshots' // 持久化到本地存储
    },

    actions: {
        // 保存快照
        saveSnapshot(name: string, snapshot: GraphSnapshot) {
            this.savedSnapshots[name] = {
                ...snapshot,
                timestamp: new Date().toLocaleString()
            }
        },
        // 重命名
        renameSnapshot(oldName: string, newName: string) {
            if (this.savedSnapshots[oldName]) {
                this.savedSnapshots[newName] = this.savedSnapshots[oldName]
                delete this.savedSnapshots[oldName]
            }
        },
        // 删除快照
        deleteSnapshot(id: string) {
            delete this.savedSnapshots[id];
        },
        // 获取所有快照列表
        getSnapshotList() {
            return Object.values(this.savedSnapshots).sort((a, b) => 
                new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
            );
        }
    }
})