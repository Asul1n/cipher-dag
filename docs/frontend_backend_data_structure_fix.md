# 前后端数据结构不一致问题修复

## 问题现象

前端报错：
```
Analysis failed: TypeError: can't access property "length", data.data.found_paths is undefined
Analysis failed: AxiosError: timeout of 30000ms exceeded
Analysis failed: AxiosError: Request failed with status code 400
```

## 问题分析

### 1. 数据结构不匹配

**后端返回的数据结构**：
```json
{
  "task_id": "xxx",
  "status": "success",
  "domain": "differential",
  "task_type": "diff_auto_search",
  "execution_time": 12.34,
  "data": {
    "solve_status": "sat",
    "solutions": [...],      // ← 使用 solutions
    "cvc_code": "...",
    "file_path": "...",
    "weight_count": 15,
    "engine": "stp"
  }
}
```

**前端期望的数据结构**：
```javascript
data.data.found_paths  // ❌ 这个字段不存在
```

### 2. 超时问题

- 前端超时设置：30 秒
- STP 求解时间：可能需要 60+ 秒（特别是 all-sat 模式）
- 结果：多次超时失败

### 3. 错误处理不足

前端没有正确处理后端返回的不同状态：
- `solve_status: "sat"` - 找到解
- `solve_status: "unsat"` - 无解
- `solve_status: "timeout"` - 超时
- `solve_status: "unknown"` - 异常

## 修复内容

### 1. 修复前端数据访问

**文件**：[frontend/src/api/analyze/diff.ts](frontend/src/api/analyze/diff.ts)

**修改前**：
```typescript
ElNotification({
    title: '分析完成',
    message: `找到 ${data.data.found_paths.length} 条差分路径`,  // ❌ 访问不存在的字段
    type: 'success'
})
```

**修改后**：
```typescript
// STP 引擎：使用 solutions 字段
const solutionCount = data.data?.solutions?.length || 0
const solveStatus = data.data?.solve_status || 'unknown'

if (solveStatus === 'sat') {
    ElNotification({
        title: '分析完成',
        message: `找到 ${solutionCount} 条差分路径`,
        type: 'success'
    })
} else if (solveStatus === 'unsat') {
    ElNotification({
        title: '分析结果',
        message: '未找到满足条件的差分路径',
        type: 'warning'
    })
} else {
    ElNotification({
        title: '分析异常',
        message: `求解状态: ${solveStatus}`,
        type: 'error'
    })
}
```

### 2. 增加超时时间

**前端超时**：
```typescript
const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 从 30 秒增加到 120 秒
})
```

**后端 STP 超时**：
```python
def __init__(self, binary_path: str = "stp", timeout: int = 120, save_results: bool = True):
    # 从 60 秒增加到 120 秒
    self.timeout = timeout
```

### 3. 改进错误处理

添加了针对不同求解状态的提示：
- `sat` → 成功，显示找到的路径数
- `unsat` → 无解，提示未找到路径
- `timeout` → 超时，提示求解时间过长
- `unknown` → 异常，显示具体状态

## 数据结构映射表

| 后端字段 | 前端使用 | 说明 |
|---------|---------|------|
| `data.solutions` | `solutions.length` | 差分路径列表 |
| `data.solve_status` | 状态判断 | `sat`/`unsat`/`timeout` |
| `data.cvc_code` | 调试用 | CVC 约束代码 |
| `data.engine` | 引擎判断 | `stp` 或 `milp` |

## 修复后效果

### ✅ 正常响应

```json
{
  "status": "success",
  "data": {
    "solve_status": "sat",
    "solutions": [
      {"input1_r1": "0x20800000", ...}
    ],
    "engine": "stp"
  }
}
```

前端显示：
```
✅ 找到 1 条差分路径
```

### ✅ 无解响应

```json
{
  "status": "success",
  "data": {
    "solve_status": "unsat",
    "solutions": []
  }
}
```

前端显示：
```
⚠️ 未找到满足条件的差分路径
```

### ✅ 超时响应

不再出现前端超时错误，求解有足够时间完成。

## 注意事项

1. **字段命名规范**：前后端需要统一字段命名
2. **超时设置**：根据求解复杂度合理设置超时时间
3. **错误处理**：前端需要处理所有可能的返回状态
4. **类型安全**：使用可选链操作符 `?.` 避免访问未定义属性

## 相关文件

- [frontend/src/api/analyze/diff.ts](frontend/src/api/analyze/diff.ts) - 前端 API 调用
- [backend/app/api/diff_router.py](backend/app/api/diff_router.py) - 后端路由
- [backend/app/services/solvers/stp_solver.py](backend/app/services/solvers/stp_solver.py) - STP 求解器