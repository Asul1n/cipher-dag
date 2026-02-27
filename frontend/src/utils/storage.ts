// src/utils/storage.ts

/**
 * 一个用于操作浏览器 localStorage 的工具对象
 */
export const storage = {
    /**
     * 存储数据到 localStorage
     * @param key 存储的键名
     * @param value 存储的值（可以是任何能被 JSON.stringify 序列化的类型）
     */
    set(key: string, value: any) {
        try {
            // localStorage 只能存储字符串。
            // 使用 JSON.stringify 将对象/数组等转为字符串，以便存储。
            localStorage.setItem(key, JSON.stringify(value));
        } catch (e) {
            // 捕获异常，例如：无痕模式禁用、存储空间已满等情况
            console.error(`Error saving ${key}:`, e);
        }
    },

    /**
     * 从 localStorage 读取数据
     * @param key 存储的键名
     * @param defaultValue 如果数据不存在或解析失败，返回的默认值
     * @returns 返回解析后的数据，类型为 T
     */
    get<T>(key: string, defaultValue: T): T {
        // 获取原始字符串数据
        const item = localStorage.getItem(key);
        
        // 如果 key 不存在，直接返回提供的默认值
        if (!item) return defaultValue;

        try {
            // 将获取到的字符串尝试解析回原本的数据格式（如 Object, Array, Number 等）
            return JSON.parse(item);
        } catch {
            // 如果解析出错（例如数据损坏），则安全返回默认值
            return defaultValue;
        }
    }
};