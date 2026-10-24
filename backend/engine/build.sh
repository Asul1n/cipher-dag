#!/usr/bin/env bash
# 构建 DL 研究计算引擎。产物 bin/engine 由后端 services/dl_engine/runner.py 调起。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
go build -o bin/engine ./cmd/engine
echo "built: $(pwd)/bin/engine"
