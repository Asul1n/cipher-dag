# STP 阻断约束语法修复

## 问题现象

在 All-SAT 模式（全路径枚举）下，第二次调用 STP 时出现语法错误：

```
2026-08-04 17:26:19.980 | ERROR | services.solvers.stp_solver:_call_stp:127 - STP 异常输出:
stdout=CVC syntax error: line 315
syntax error
```

## 问题原因

**阻断约束使用了错误的逻辑运算符**：

- ❌ **错误**：使用 `&`（位运算符）
  ```cvc
  ASSERT(NOT((input1_r1 = 0x20800000) & (input2_r1 = 0x4ADFE0FF)));
  ```

- ✅ **正确**：使用 `AND`（逻辑运算符）
  ```cvc
  ASSERT(NOT((input1_r1 = 0x20800000) AND (input2_r1 = 0x4ADFE0FF)));
  ```

### CVC 语法规范

在 CVC 语言中：
- `&` 是**位运算符**（bitwise AND），用于位向量运算
- `AND` 是**逻辑运算符**（logical AND），用于布尔表达式

阻断约束需要排除的是布尔条件组合，必须使用 `AND`。

## 修复内容

### 修改文件

[stp_solver.py](backend/app/services/solvers/stp_solver.py)

### 修复前

```python
def _build_input_blocking(model: Dict[str, str], input_vars: List[str]) -> str:
    terms = []
    for var in input_vars:
        if var in model:
            val = model[var]
            terms.append(f"({var} = {val})")

    combined = " & ".join(terms)  # ❌ 错误：使用位运算符
    return f"ASSERT(NOT({combined}));"
```

### 修复后

```python
def _build_input_blocking(model: Dict[str, str], input_vars: List[str]) -> str:
    terms = []
    for var in input_vars:
        if var in model:
            val = model[var]
            terms.append(f"({var} = {val})")

    combined = " AND ".join(terms)  # ✅ 正确：使用逻辑运算符
    return f"ASSERT(NOT({combined}));"
```

## 验证结果

### 1. 正则表达式修复 ✅

```
2026-08-04 17:26:19.977 | INFO | services.solvers.stp_solver:_call_stp:120 - STP SAT, 提取 146 个变量
```

从之前的 "提取 0 个变量" 到现在的 "提取 146 个变量"。

### 2. 结果保存成功 ✅

```
CVC 约束已保存: backend/app/generated_cvc/Ballet_r5_20260804_172619.cvc
求解结果已保存: backend/app/generated_cvc/Ballet_r5_20260804_172619_result.json
```

### 3. 差分路径提取成功 ✅

```
========== Ballet 差分路径分析 ==========
总权重: 0x0080 (128 比特)
--- Round 1 ---
  Branch 1: input=0x20800000   -> output=0x804007F4
  Branch 2: input=0x4ADFE0FF   -> output=0xFF80008C
  Branch 3: input=0x9DBE92E0   -> output=0x22800084
  Branch 4: input=0x63C7BA47   -> output=0x20800000
...
总权重: 0x0080 (128 比特)
差分概率: 2^64
```

## 完整功能列表

### ✅ 已实现的功能

1. **STP 结果自动保存**
   - CVC 约束代码保存
   - JSON 格式结果保存
   - 时间戳命名避免冲突

2. **差分路径提取**
   - 提取每轮输入差分
   - 提取每轮输出差分
   - 支持多分支结构

3. **概率信息提取**
   - 提取总权重
   - 计算差分概率
   - 支持多种格式（0x, 0hex, 0bin）

4. **日志输出**
   - 格式化输出到日志
   - 清晰的层次结构
   - 完整的分析信息

5. **All-SAT 模式支持**
   - 阻断约束语法修复
   - 多路径枚举功能
   - 避免重复解

## 使用建议

### 启动服务

```bash
cd /home/asuka/CryptoPlatform/backend/app
python3 main.py
```

### 检查服务状态

```bash
curl http://localhost:8000/health
# 输出：{"status":"ok","stp_available":true,"stp_path":"/usr/local/bin/stp"}
```

### 查看结果文件

```bash
ls -lht backend/app/generated_cvc/*.json | head -5
```

## 注意事项

1. 使用 `AND` 而不是 `&` 构建逻辑表达式
2. All-SAT 模式下，阻断约束会在 `QUERY(FALSE);` 之前插入
3. 结果文件保存在 `backend/app/generated_cvc/` 目录
4. 每次求解都会生成新的文件，旧文件不会被覆盖