# backend/tests/test_dl_engine_runner.py
"""runner：子进程封装的 NDJSON 协议解析 / 错误传播 / 缺二进制引导 / 事件落盘。"""
import json
import stat
import textwrap

import pytest

from cipher_dag.services.dl_engine import runner


@pytest.fixture
def stub_engine(tmp_path, monkeypatch):
    """生成一个假 engine 脚本：按 params 分支输出事件流。"""
    stub = tmp_path / "engine"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        + textwrap.dedent(
            """
            import json, sys
            params = json.loads(sys.stdin.readline())
            if params.get("boom"):
                print(json.dumps({"type": "error", "message": "炸了"}), flush=True)
                sys.exit(1)
            if params.get("crash"):
                print("panic: boom", file=sys.stderr)
                sys.exit(2)
            print(json.dumps({"type": "progress", "done": 1, "total": 2}), flush=True)
            print(json.dumps({"type": "result", "corr": 0.5}), flush=True)
            """
        ).strip()
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(stub))
    return stub


def test_happy_path_forwards_events_and_returns_result(stub_engine):
    events = []
    res = runner.run_engine("correlate", {"dx": "0211"}, on_event=events.append)
    assert res["corr"] == 0.5
    assert events[0]["type"] == "progress"
    assert events[-1]["type"] == "result"


def test_error_event_raises_engine_error(stub_engine):
    with pytest.raises(runner.EngineError, match="炸了"):
        runner.run_engine("correlate", {"boom": True})


def test_nonzero_exit_without_error_event_raises_with_stderr(stub_engine):
    with pytest.raises(runner.EngineError, match="panic: boom"):
        runner.run_engine("correlate", {"crash": True})


def test_missing_binary_raises_not_built(tmp_path, monkeypatch):
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(tmp_path / "nope"))
    with pytest.raises(runner.EngineNotBuiltError, match="build.sh"):
        runner.run_engine("correlate", {})


def test_log_path_tees_events_to_ndjson(stub_engine, tmp_path):
    log = tmp_path / "jobs" / "j1.ndjson"
    events = []
    res = runner.run_engine("correlate", {}, on_event=events.append, log_path=log)
    assert res["corr"] == 0.5
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    types = [e["type"] for e in lines]
    assert "progress" in types
    assert "result" in types
    assert len(lines) == len(events)


def test_jobs_param_injects_gomaxprocs_and_engine_jobs(tmp_path, monkeypatch):
    """并发控制：runner 按 params.jobs 给子进程注入 GOMAXPROCS / CRYPT_ENGINE_JOBS。"""
    stub = tmp_path / "engine_env"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "sys.stdin.readline()\n"
        "print(json.dumps({\"type\": \"result\",\n"
        "                  \"gomaxprocs\": os.environ.get(\"GOMAXPROCS\"),\n"
        "                  \"engine_jobs\": os.environ.get(\"CRYPT_ENGINE_JOBS\")}), flush=True)\n"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(stub))
    res = runner.run_engine("correlate", {"jobs": 4})
    assert res["gomaxprocs"] == "4"
    assert res["engine_jobs"] == "4"


def test_checkpoint_env_injection(tmp_path, monkeypatch):
    stub = tmp_path / "engine_ckpt"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "sys.stdin.readline()\n"
        "print(json.dumps({\"type\": \"result\",\n"
        "                  \"ckpt\": os.environ.get(\"CRYPT_ENGINE_CHECKPOINT\"),\n"
        "                  \"hash\": os.environ.get(\"CRYPT_ENGINE_PARAMS_HASH\")}), flush=True)\n"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(stub))
    res = runner.run_engine("correlate", {
        "checkpoint_file": "/tmp/job.ckpt.json", "params_hash": "abc123"})
    assert res["ckpt"] == "/tmp/job.ckpt.json"
    assert res["hash"] == "abc123"
