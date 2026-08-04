# STP 求解结果保存与提取功能

## 功能概述

实现了将 STP 求解结果自动保存到文件，并提取每轮输入输出和概率信息输出到日志的功能。

## 修改的文件

### 1. backend/app/services/solvers/stp_solver.py

**新增功能**：
- 添加了结果保存目录 `generated_cvc`
- 新增 `_save_and_analyze_results` 方法，自动保存结果并提取分析
- 新增 `_format_solution_as_stp_output` 方法，格式化输出

**保存的文件**：
- `{algorithm}_r{rounds}_{timestamp}.cvc` - CVC 约束代码
- `{algorithm}_r{rounds}_{timestamp}_result.json` - JSON 格式的求解结果

**日志输出内容**：
```
============================================================
差分路径 #1 (模式: single)
============================================================
========== TestCipher 差分路径分析 ==========
总权重: 0hex0080 (128 比特)
--- Round 1 ---
  Branch 1: input=0hex20800000 -> output=0hex804007F4
  Branch 2: input=0hex4ADFE0FF -> output=0hexFF80008C
  Branch 3: input=N/A          -> output=N/A
  Branch 4: input=N/A          -> output=N/A
========== 分析结束 ==========
总权重: 0hex0080 (128 比特)
差分概率: 2^64
共找到 1 条差分路径
```

### 2. backend/app/services/exporters/extractor.py

**新增功能**：
- `parse_weight_value` 函数：支持解析 `0x`, `0hex`, `0bin` 等多种前缀的权重值
- 改进正则表达式：兼容 STP 输出的 `:=` 和 `=` 两种格式

**提取的信息**：
- 每轮各分支的输入差分（`input{branch}_r{round}`）
- 每轮各分支的输出差分（`output{branch}_r{round}`）
- 总权重（`total_weight`）
- 差分概率（基于权重计算）

### 3. backend/app/api/diff_router.py

**修改内容**：
- 传递算法名称、分支数、轮数等参数给 STP solver
- 修复了前端 mode 参数映射问题

## 使用方法

### 自动保存（推荐）

在调用 STP solver 时，会自动保存结果：

```python
solver = STPSolver(save_results=True)
solutions = solver.solve(
    cvc_code,
    config,
    algorithm_name="Ballet",
    branch_num=4,
    round_num=5
)
```

### 手动提取

```python
from app.services.exporters.extractor import (
    parse_stp_counterexample,
    extract_total_weight,
    log_differential_trail
)

# 解析 STP 输出文件
diffs = parse_stp_counterexample("path/to/stp_output.txt", branch_num=4)

# 提取权重
weight = extract_total_weight("path/to/stp_output.txt")

# 输出完整日志
log_differential_trail(
    "path/to/stp_output.txt",
    algorithm_name="Ballet",
    branch_num=4,
    round_num=5
)
```

## 结果文件格式

### JSON 文件结构

```json
{
  "algorithm": "Ballet",
  "rounds": 5,
  "branches": 4,
  "mode": "all_sat",
  "timestamp": "20260804_164824",
  "solution_count": 3,
  "solutions": [
    {
      "input1_r1": "0hex20800000",
      "input2_r1": "0hex4ADFE0FF",
      "output1_r1": "0hex804007F4",
      "output2_r1": "0hexFF80008C",
      "total_weight": "0hex0080"
    }
  ]
}
```

## 测试

运行测试脚本：

```bash
cd /home/asuka/CryptoPlatform/backend
python3 test_stp_save.py
```

## 注意事项

1. 结果文件保存在 `backend/app/generated_cvc/` 目录
2. 文件名格式：`{algorithm}_r{rounds}_{timestamp}.{ext}`
3. 支持 STP 输出的多种格式：`0x`, `0hex`, `0bin` 前缀
4. 兼容 STP counterexample 的 `:=` 和 `=` 两种赋值格式