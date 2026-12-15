import json
import shutil
import subprocess
import sys
from datetime import date

import httpx
import pytest

from pipeline import __main__ as manager, mcp_server


def configure(workspace, monkeypatch, item):
    monkeypatch.setenv("USERPROFILE", str(workspace))
    monkeypatch.setenv("HOME", str(workspace))
    config = workspace / ".ai_doc" / "mcp.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"resources": {"qa": item}}), encoding="utf-8")
    monkeypatch.setattr(mcp_server, "CONFIG", config)
    return config


def test_stdio_pipeline(workspace, monkeypatch):
    # Real SDK client/server handshake, separate server process, no network.
    path = workspace / "private-example"
    path.write_text("hidden-value", encoding="utf-8")
    config = configure(workspace, monkeypatch, {"type": "file", "path": str(path)})
    with pytest.raises(ValueError):
        manager.read(config)
    project = workspace / "project"
    for folder in ("pipeline", "config", "skill", "prompt"):
        shutil.copytree(manager.ROOT / folder, project / folder)
    task = workspace / "task.md"
    task.write_text("test task", encoding="utf-8")
    command = [sys.executable, "-m", "pipeline", "--task", str(task), "--resource", "qa"]
    subprocess.run(command, cwd=project, check=True)
    path.unlink()
    assert subprocess.run(command, cwd=project).returncode == 1
    run, = (project / "runs").iterdir()
    assert json.loads((run / "request.json").read_text(encoding="utf-8")) == {
        "system": manager.system_prompt("analyst"), "input": "test task"
    }


def test_private_https(workspace, monkeypatch):
    configure(workspace, monkeypatch, {"type": "https", "url": "https://private.invalid",
                                       "token": "hidden-token"})
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(302, headers={"location": "https://other.invalid"}, text="hidden-body")

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(respond), **kw))
    assert mcp_server.check_resource("qa") is False
    assert len(calls) == 1
    assert calls[0].headers["Authorization"] == "Bearer hidden-token"
    assert mcp_server.check_resource("../file") is False
    assert mcp_server.check_resource("missing") is False
    assert len(calls) == 1
    log = (workspace / "log" / f"{date.today()}.log").read_text(encoding="utf-8")
    assert "private" not in log and "hidden" not in log and "missing" not in log


def test_failure_log(workspace, monkeypatch):
    monkeypatch.setattr(manager, "ROOT", workspace)
    run = workspace / "runs" / ("a" * 32)
    run.mkdir(parents=True)
    manager.save(run / "state.json", {"stage": "developer"})
    manager.save(run / "plan.json", {})
    reply = workspace / "reply.py"
    reply.write_text("private_value(", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["pipeline", "--resume", str(run), "--reply", str(reply)])
    with pytest.raises(SyntaxError):
        manager.main()
    manager.accept(run, "reviewer", '{"approved":false,"comments":["private_reason"]}')
    data = (workspace / "log" / f"{date.today()}.log").read_text(encoding="utf-8")
    assert "private" not in data
    first, second = map(json.loads, data.splitlines())
    assert first["event"] == "SyntaxError" and first["line"] == 1
    assert second["event"] == "rejected" and second["comments"] == 1
    assert first["run"] == second["run"] == run.name


def test_pytest_failure_logging(workspace):
    shutil.copy(manager.ROOT / "conftest.py", workspace)
    shutil.copytree(manager.ROOT / "pipeline", workspace / "pipeline")
    (workspace / "test_example.py").write_text(
        "def test_sample():\n    assert False, 'private_data'\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_example.py"],
                            cwd=workspace, capture_output=True)
    assert result.returncode == 1
    data = (workspace / "log" / f"{date.today()}.log").read_text(encoding="utf-8")
    assert "private_data" not in data
    assert json.loads(data)["event"] == "call_failed"
