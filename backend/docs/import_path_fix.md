# 导入路径问题修复

## 问题描述

在 `stp_solver.py` 中添加结果保存功能后，服务启动时出现模块导入错误：

```
ModuleNotFoundError: No module named 'app'
```

## 问题原因

项目中使用的是**相对导入**方式（如 `from schemas.analysis_schema import ...`），但我在修改文件时使用了**绝对导入**（`from app.schemas.analysis_schema import ...`），导致模块路径解析失败。

## 修复内容

### 修改的文件

1. **backend/app/services/solvers/base_solver.py**
   - ❌ 错误：`from app.schemas.analysis_schema import SolveStatus`
   - ✅ 修复：`from schemas.analysis_schema import SolveStatus`

2. **backend/app/services/solvers/stp_solver.py**
   - ❌ 错误：使用 `sys.path.append` 和直接导入 extractor
   - ✅ 修复：`from services.exporters.extractor import ...`

3. **backend/app/services/solvers/milp_solver.py**
   - ❌ 错误：`from app.schemas.analysis_schema import ...`
   - ✅ 修复：`from schemas.analysis_schema import ...`

### 修复方法

批量修复所有使用绝对导入的文件：

```bash
for file in /home/asuka/CryptoPlatform/backend/app/services/solvers/*.py; do
    sed -i 's/^from app\.schemas\./from schemas./g' "$file"
    sed -i 's/^from app\.services\./from services./g' "$file"
done
```

## 验证结果

### 1. 模块导入测试

```bash
cd /home/asuka/CryptoPlatform/backend/app
python3 -c "from services.solvers.stp_solver import STPSolver; print('✅ STPSolver 导入成功')"
# 输出：✅ STPSolver 导入成功
```

### 2. 服务健康检查

```bash
curl http://localhost:8000/health
# 输出：{"status":"ok","stp_available":true,"stp_path":"/usr/local/bin/stp"}
```

### 3. 服务运行状态

服务正常运行，监听在 `localhost:8000`。

## 导入规范

在项目中应使用**相对导入**：

```python
# ✅ 正确（相对导入）
from schemas.analysis_schema import SearchConfig
from services.exporters.extractor import parse_stp_counterexample

# ❌ 错误（绝对导入）
from app.schemas.analysis_schema import SearchConfig
from app.services.exporters.extractor import parse_stp_counterexample
```

## 注意事项

1. 项目的工作目录是 `backend/app`，所有导入都基于此目录
2. 使用 `uvicorn.run("main:app", ...)` 启动服务
3. 不要使用 `sys.path.append` 来导入项目内部模块
4. 如遇到导入问题，检查是否使用了绝对导入路径