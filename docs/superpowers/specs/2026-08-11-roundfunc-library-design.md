# 轮函数库设计与 Capture 再现修复

**日期**: 2026-08-11  
**状态**: 设计阶段  
**作者**: Claude  
**版本**: 1.0

---

## 1. 概述

### 1.1 背景

CryptoPlatform 是一个密码学分析平台，用户通过 X6 画布搭建轮函数图（xor、rotate、sbox、plain-var、constant 等节点），进行差分/线性/DLCT 分析。

现有两个相关的薄弱环节：

1. **快照（Capture）功能**：用户把当前画布的轮函数保存为"工作区映射"（快照），之后点恢复。但恢复存在**位置/连线问题**（节点位置乱、连线断开或连错端口），且**刷新页面后再恢复表现更差甚至失败**。根因是快照保存的是**原始 X6 cell 数据**（`edge.getSource()` 返回的 `{cell, port}` 引用、含 reactive 数据的 node data），经 JSON 序列化往返后端口引用和 data 会损坏。平台上同时存在两种图表示：分析导出用的 `roundFunction` 规范格式，与快照用的原始 cell 格式，各自维护。

2. **预设密码库**：现有预设只有后端硬编码的 S-box 数据库（AES / PRESENT / DES 8 个 S 盒）。用户需要更完整的**轮函数库**：内置常用完整轮函数模板 + 用户可将自己搭建的轮函数存入库中随时调用，并保存名称/分支数/比特数等基本信息，用标签标识。

### 1.2 目标

1. **统一图数据格式**：定义唯一的、可安全 JSON 序列化的规范轮函数图格式，分析导出、快照、轮函数库三者共用，根治"刷新后恶化"。
2. **修复 Capture 再现**：用统一渲染器重写快照的保存/恢复，解决位置乱、连线断/错端口的问题。
3. **轮函数库**：升级现有 Capture 快照功能为后端持久化的轮函数库——内置预设模板（SPN + ARX 类）+ 用户自定义条目，带名称/分支数/比特数元数据与标签，可搜索过滤、加载到画布、编辑删除。

### 1.3 范围

- **数据格式**：规范轮函数图格式 `RoundFunctionGraph`（version 1）+ 库条目 `RoundFunctionEntry`
- **后端**：`roundfunc` 服务（本地 JSON 文件持久化）+ 6 个 REST API + 内置预设种子
- **前端**：统一导出/渲染 composable、快照保存/恢复重写、PropertyPanel 轮函数库 UI、旧快照自动迁移
- **测试**：后端 LibraryStore/API 单测；前端导出→渲染→导出往返一致性回归测试

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端（Vue 3 + X6）                     │
├─────────────────────────────────────────────────────────────┤
│ PropertyPanel（轮函数库 UI）        useRoundFunctionGraph.ts  │
│  - 卡片列表 + 标签 + 搜索     ┌────▶  exportCurrentToRoundFun │
│  - 保存/加载/编辑/删除        │      renderRoundFunctionToG   │
│  - useRoundFunctionStore ◀────┘         （统一渲染器）        │
│  useSnapshotActions（重写，复用统一渲染器）                    │
└───────────────────────────────────┬─────────────────────────┘
                                    │ REST（/analyze/roundfunc）
┌───────────────────────────────────▼─────────────────────────┐
│                     后端（FastAPI）                          │
├─────────────────────────────────────────────────────────────┤
│ roundfunc_router.py ─▶ roundfunc/library.py（LibraryStore）  │
│                          - JSON 文件持久化（原子写入）        │
│                          - 预设种子（仅首次运行）             │
│                          - CRUD / migrate                    │
│ roundfunc/presets.py（内置预设模板：AES/PRESENT/SPECK/       │
│                        SIMON/CHAM 规范图数据 + 元数据）       │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 设计原则

1. **单一图格式**：所有图数据的存储、传输、重建统一走规范格式，消除"两套表示并存"。
2. **单一渲染入口**：库的"加载到画布"和快照的"恢复"共用同一个渲染函数，行为一致、只维护一处。
3. **后端权威存储**：预设与自定义统一由后端管理，本地 JSON 文件持久化，跨浏览器可靠。
4. **自包含条目**：每条库条目内嵌完整图数据（含 S 盒表内容），恢复不依赖外部拉取。
5. **无用户体系**：单机本地工具，不引入登录/数据库，持久化用本地 JSON 文件即可。

---

## 3. 数据模型

### 3.1 规范轮函数图格式 `RoundFunctionGraph`

唯一存储/传输格式，带版本号，可安全 JSON 序列化往返：

```jsonc
{
  "version": 1,
  "nodes": [
    {
      "id": "node-abc123",              // 稳定唯一 ID
      "name": "XOR_1",                  // 显示名
      "type": "xor",                    // 节点类型（xor/plain-var/sbox/rotate/modadd/constant/key-var...）
      "x": 120, "y": 80,                // 布局位置
      "props": {                        // 业务数据，用于重建节点
        "bitwidth": 8,
        "mode": "input",                // plain-var 的 input/output（决定端口）
        "value": "0x00",                // constant
        "offset": 1, "direction": "left",  // rotate
        "sbox_content": [...],          // sbox 完整置换表（自包含）
        "preset_name": "aes"            // sbox 预设名引用（可选）
      }
    }
  ],
  "edges": [
    {
      "source": "node-abc123", "sourcePort": "out",   // 节点 ID + 端口 ID 精确对接
      "target": "node-def456", "targetPort": "in"
    }
  ]
}
```

要点：

- 边用**节点 ID + 端口 ID** 引用。现状快照用 `edge.getSource()` 返回的 `{cell, port}` 对象，经 JSON 往返后端口引用失真——这是连线问题的根因，规范格式消除之。
- `props.mode` 决定 plain-var 节点端口形态（input → 只有 out 口，output → 只有 in 口），解决恢复后端口数量不对、边连不上的问题。
- 节点存位置 → 恢复时布局不变，解决"位置乱"。
- `props` 承载重建节点所需的全部业务数据；S 盒存完整表内容，条目自包含。

### 3.2 库条目 `RoundFunctionEntry`

```jsonc
{
  "id": "uuid",
  "name": "AES Round",
  "branchNum": 4, "bitwidth": 8,                 // 元数据（保存时自动推断 + 可改）
  "tags": ["SPN", "AES", "4路", "8bit"],         // 自动生成 + 可追加
  "isPreset": true,                              // 是否内置
  "source": "preset" | "custom" | "migrated",    // 来源（迁移标记用）
  "graph": { "version": 1, "nodes": [...], "edges": [...] },
  "createdAt": "...", "updatedAt": "..."
}
```

- **名称允许重复**（唯一标识是 id），避免重名卡住用户。
- `source: "migrated"` 用于标识从旧 localStorage 快照迁入的条目。

---

## 4. 后端设计

### 4.1 模块划分

```
backend/app/services/roundfunc/
  __init__.py
  presets.py      # 内置预设模板定义（AES/PRESENT/SPECK/SIMON/CHAM 的规范图数据 + 元数据 + 标签）
  library.py      # LibraryStore：JSON 文件持久化 + CRUD + 预设种子 + 迁移
backend/app/schemas/roundfunc_schema.py   # Pydantic：RoundFunctionEntry / RoundFunctionGraph / 请求响应模型
backend/app/api/roundfunc_router.py       # REST API，注册进 main_router.py
```

### 4.2 LibraryStore 持久化

- 数据文件：`backend/app/data/roundfunc_library.json`（路径走现有 config）
- **预设种子**：首次运行（文件不存在）时写入内置预设；文件已存在则**不重写**——用户删掉的预设保持删除，只有后端数据重置才回来。
- 读写：单机场景，用文件锁 + **原子写入**（临时文件 + rename），避免并发写坏文件。

### 4.3 REST API

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/roundfunc` | 列出全部条目（预设 + 自定义 + 迁移） |
| GET | `/roundfunc/{id}` | 获取单条详情（含 graph） |
| POST | `/roundfunc` | 新建（保存当前画布 / 迁移写入） |
| PUT | `/roundfunc/{id}` | 更新（名称/分支数/比特数/标签/graph） |
| DELETE | `/roundfunc/{id}` | 删除 |
| POST | `/roundfunc/migrate` | 批量迁入旧快照（带 `source: "migrated"`） |

- 搜索和标签过滤在**前端**做（本地库条目量小，前端过滤更跟手），后端只负责存和取。
- 路由前缀 `/analyze/roundfunc`，对齐现有 `/analyze/sbox` 的路径风格。
- Pydantic 模型校验，沿用现有 schema 组织方式。

---

## 5. 前端设计

### 5.1 统一渲染 composable `useRoundFunctionGraph.ts`

两个方向功能，库的"加载"和快照的"恢复"共用：

- **导出** `exportCurrentToRoundFunction()`：从当前 X6 画布 + nodeStore/edgeStore → 规范图格式（节点带位置/props，边按 ID+端口对接）。
- **渲染** `renderRoundFunctionToGraph(canonical)`：清空画布 → 按规范格式重建 X6 图。这是**唯一**渲染入口，被"库加载"和"快照恢复"两个场景共用。

渲染关键细节：

- 按 `type` 建 shape `cipher-{type}`，位置取节点 x/y。
- **按 `props.mode` 重建 plain-var 端口**（input → 只有 out 口，output → 只有 in 口），否则恢复后端口数量不对、边连不上。
- 边用 `source/sourcePort → target/targetPort` 精确对接。
- 恢复期间用 `silent/imported` 标记，避免 `node:added` 事件把节点重复写进 store，结束后手动同步 store。
- S 盒节点存完整表内容（自包含），恢复不依赖重新拉取。现有 `/analyze/sbox` 的 S 盒节点预设功能**保留不动**，仍作为 S 盒节点的预设数据来源；本轮函数库新增的是"完整轮函数"这一层预设。

### 5.2 重写 `useSnapshotActions.ts`

- `handleTakeSnapshot`：改为导出规范格式存储（不再存 X6 原始 cell 数据）。
- `handleRestore`：改用 `renderRoundFunctionToGraph`。
- 去掉原始 cell 序列化逻辑。

### 5.3 保存时元数据自动推断

点保存 → 弹窗（名称必填，分支数/比特数预填可改，标签自动生成可追加）：

- **分支数**：数 input 模式的 plain-var 节点数。
- **比特数**：取 input 节点的 bitwidth（不一致时取出现次数最多的值），回退用项目配置 `blockSize / branchNum`。

### 5.4 API 层 + Pinia store

- `frontend/src/api/roundfunc.ts`：封装 6 个后端端点。
- `frontend/src/stores/useRoundFunctionStore.ts`：
  - state：`entries[]`、`loading`、`searchQuery`、`activeTagFilter`
  - actions：`fetchAll()`、`saveNew()`、`updateEntry()`、`removeEntry()`、`migrateOldSnapshots()`

### 5.5 PropertyPanel 轮函数库 UI

将 "Workspace Mappings" 区域升级为"轮函数库"：

```
┌─ 轮函数库 ─────────────────────────┐
│ [保存当前画布]          [搜索...]   │
│ 标签过滤： [全部] [SPN] [ARX] [自定义]│
│ ┌────────────────────────────────┐ │
│ │ AES Round              [预设]  │ │
│ │ 4路 × 8bit  ·  SPN · AES       │ │
│ │           [加载] [编辑] [删除]  │ │
│ ├────────────────────────────────┤ │
│ │ 我的SPECK变体          [自定义] │ │
│ │ 2路 × 32bit · ARX · SPECK · 自改│ │
│ │           [加载] [编辑] [删除]  │ │
│ └────────────────────────────────┘ │
└──────────────────────────────────┘
```

- **卡片式列表**：名称 + 来源徽标（预设/自定义/迁移）+ 小标签 chips + 元数据行（分支数 × 比特数）。
- **搜索框**：按名称/标签过滤。
- **标签过滤行**：点选 tag chip 筛选。
- **加载**：点击 → 确认覆盖当前画布 → `renderRoundFunctionToGraph` 载入。
- **编辑**：弹窗改名称/分支数/比特数/标签，PUT 保存。
- **删除**：确认后 DELETE。

### 5.6 清理旧快照

`useSnapshotStore.ts`（pinia + localStorage）被新的库 store 取代，旧引用删除。

---

## 6. 迁移与错误处理

### 6.1 旧快照自动迁移

- 前端加载时检查 localStorage `analysis-snapshots`。
- 非空则**尽力转换**为规范格式（旧的原始 cell 数据经 JSON 往返后可能已部分损坏）：节点可转的转（id/type/位置/data），边能解析出 cell 引用的转成 ID+端口（端口缺失时默认取第一个 out/in 口），转不了的跳过并计数。
- 批量 POST `/roundfunc/migrate`，条目带 `source: "migrated"` 徽标。
- 成功后清空 localStorage key，toast「已迁移 N 条旧快照」。

### 6.2 错误处理

- 后端不可达/API 失败 → 前端 toast 报错，**画布状态不受影响**（保存/加载都在成功后才会动画布）。
- 后端文件写入失败 → 返回 500 + 明确消息。
- 迁移部分失败 → 报告成功/跳过数量，不中断。

---

## 7. 测试

### 7.1 后端

- LibraryStore：增删改查、首次种子、已有文件不重种子、原子写入。
- migrate 端点：批量建条目 + source 标记。
- Schema 校验。

### 7.2 前端

- **关键回归测试**：`exportCurrentToRoundFunction()` → `renderRoundFunctionToGraph()` → 再导出 → 结构相等（nodes/edges 一致）——修复"再现表现"的看门测试。
- 端口正确性：plain-var input/output 渲染后端口数量正确。
- 库 store：fetch/save/update/delete（mock API）。
- 迁移：localStorage → API 载荷转换。

---

## 8. 非目标（Out of Scope）

- 不引入用户账号/权限/多用户共享。
- 不引入数据库，持久化仅用本地 JSON 文件。
- 不做服务端标签过滤/搜索（前端本地过滤足够）。
- 不迁移 X6 画布内的辅助/插件生成节点（仅业务节点入库）。
- 轮函数库暂不区分"私有/共享"等可见性模型。
