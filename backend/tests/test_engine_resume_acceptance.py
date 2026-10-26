"""真实引擎中途 kill 后续跑：结果必须与完整运行逐位一致。"""
import json
import os
import subprocess
import time
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[1] / "engine" / "bin" / "engine"
PARAMS = {"dx": "8100", "dy": "8102", "mx": "0008", "my": "0008",
          "rounds": 4, "mode": "keyless"}


def _env(ckpt: Path) -> dict:
    e = os.environ.copy()
    e["CRYPT_ENGINE_CHECKPOINT"] = str(ckpt)
    e["CRYPT_ENGINE_PARAMS_HASH"] = "resume-acceptance"
    return e


def _run(ckpt: Path):
    p = subprocess.Popen(
        [str(BIN), "correlate"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, env=_env(ckpt))
    assert p.stdin is not None and p.stdout is not None
    p.stdin.write(json.dumps(PARAMS))
    p.stdin.close()
    result = None
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        evt = json.loads(line)
        if evt.get("type") == "result":
            result = evt
    p.wait(timeout=300)
    return result, p.returncode


def _done_chunks(ckpt: Path) -> int:
    try:
        data = json.loads(ckpt.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    unit = (data.get("units") or {}).get("scan") or {}
    return sum(1 for v in unit.get("done", []) if v)


@pytest.mark.slow
def test_correlate_kill_and_resume_bit_identical(tmp_path):
    if not os.access(BIN, os.X_OK):
        pytest.skip("engine 未构建：先在 backend/engine 执行 ./build.sh")

    ref, rc = _run(tmp_path / "ref.ckpt.json")
    assert rc == 0 and ref is not None

    ckpt = tmp_path / "job.ckpt.json"
    p = subprocess.Popen(
        [str(BIN), "correlate"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, env=_env(ckpt))
    assert p.stdin is not None and p.stdout is not None
    p.stdin.write(json.dumps(PARAMS))
    p.stdin.close()

    done = 0
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        evt = json.loads(line)
        if evt.get("type") != "progress":
            continue
        time.sleep(0.05)  # 让节流写盘有机会落盘
        done = _done_chunks(ckpt)
        if done >= 1:
            p.kill()
            p.wait()
            break
    else:
        p.kill()
        p.wait()

    assert done >= 1, "中断前应至少有一个 chunk 落盘（否则没有验证到续跑）"
    assert p.returncode != 0

    resumed, rc = _run(ckpt)
    assert rc == 0 and resumed is not None
    assert resumed["corr"] == ref["corr"], (
        f"续跑结果 {resumed['corr']} != 完整运行 {ref['corr']}")
    assert not ckpt.exists(), "成功后检查点应被删除"


TC_PARAMS = {
    "r1": 1, "rm": 1, "r2": 1, "mode": "keyless",
    "deltaItems": [{"dx": "0211", "dy": "0a04", "delta": "80008000"}],
    "muItems": [{"lam": "00040004", "mu": "00020000"}],
}


def _run_tc(ckpt: Path):
    p = subprocess.Popen(
        [str(BIN), "three-cut"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, env=_env(ckpt))
    assert p.stdin is not None and p.stdout is not None
    p.stdin.write(json.dumps(TC_PARAMS))
    p.stdin.close()
    result = None
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        evt = json.loads(line)
        if evt.get("type") == "result":
            result = evt
    p.wait(timeout=300)
    return result, p.returncode


def _done_any(ckpt: Path) -> int:
    try:
        data = json.loads(ckpt.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    total = 0
    for unit in (data.get("units") or {}).values():
        total += sum(1 for v in unit.get("done", []) if v)
    return total


@pytest.mark.slow
def test_three_cut_kill_and_resume_bit_identical(tmp_path):
    if not os.access(BIN, os.X_OK):
        pytest.skip("engine 未构建：先在 backend/engine 执行 ./build.sh")

    ref, rc = _run_tc(tmp_path / "tc-ref.ckpt.json")
    assert rc == 0 and ref is not None

    ckpt = tmp_path / "tc-job.ckpt.json"
    p = subprocess.Popen(
        [str(BIN), "three-cut"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, env=_env(ckpt))
    assert p.stdin is not None and p.stdout is not None
    p.stdin.write(json.dumps(TC_PARAMS))
    p.stdin.close()

    done = 0
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        evt = json.loads(line)
        if evt.get("type") != "progress":
            continue
        time.sleep(0.05)
        done = _done_any(ckpt)
        if done >= 1:
            p.kill()
            p.wait()
            break
    else:
        p.kill()
        p.wait()

    assert done >= 1, "中断前应至少有一个 chunk 落盘"
    resumed, rc = _run_tc(ckpt)
    assert rc == 0 and resumed is not None
    assert resumed["rows"] == ref["rows"]
    assert resumed["totals"] == ref["totals"]
    assert not ckpt.exists()
