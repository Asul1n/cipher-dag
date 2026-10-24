# backend/app/services/dl_engine/runner.py
"""Go 计算引擎子进程封装。

协议（backend/engine/cmd/engine/main.go 的注释是唯一权威）：
  参数经 stdin 传一行 JSON；stdout 逐行 NDJSON：
    {"type":"stage","name":...} / {"type":"progress","done":n,"total":m}
    {"type":"key_done",...} / {"type":"result",...}（最后一条）
    {"type":"error","message":...}（随后退出码 1）
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional

_DEFAULT_BIN = Path(__file__).resolve().parents[3] / "engine" / "bin" / "engine"
_STDERR_TAIL = 2048


class EngineError(RuntimeError):
    """引擎执行失败（error 事件 / 非零退出 / 输出无 result）。"""


class EngineNotBuiltError(EngineError):
    """引擎二进制不存在——需要先构建。"""


def engine_bin() -> str:
    return os.environ.get("CRYPT_ENGINE_BIN") or str(_DEFAULT_BIN)


def engine_available() -> bool:
    return os.access(engine_bin(), os.X_OK)


def run_engine(subcommand: str, params: Dict[str, Any],
               on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
               timeout_s: Optional[float] = None) -> Dict[str, Any]:
    """同步跑一个引擎子命令，返回 result 事件的负载。"""
    bin_path = engine_bin()
    if not os.access(bin_path, os.X_OK):
        raise EngineNotBuiltError(
            f"计算引擎未构建（{bin_path} 不存在）：请在 backend/engine/ 下执行 ./build.sh")

    proc = subprocess.Popen(
        [bin_path, subcommand],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True)
    try:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(params) + "\n")
        proc.stdin.close()

        result: Optional[Dict[str, Any]] = None
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue  # 引擎的非 JSON 输出一律忽略
            if on_event is not None:
                on_event(evt)
            etype = evt.get("type")
            if etype == "result":
                result = evt
            elif etype == "error":
                proc.kill()
                raise EngineError(str(evt.get("message", "引擎错误")))
        rc = proc.wait(timeout=timeout_s)
    finally:
        if proc.poll() is None:
            proc.kill()
        stderr_tail = (proc.stderr.read()[-_STDERR_TAIL:] if proc.stderr else "")

    if rc != 0:
        raise EngineError(f"引擎退出码 {rc}：{stderr_tail or '（无 stderr）'}")
    if result is None:
        raise EngineError(f"引擎未输出 result 事件：{stderr_tail or '（无 stderr）'}")
    return result
