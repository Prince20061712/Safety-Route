import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import launch_saferoute as launcher


@pytest.mark.parametrize("data,expected", [
    ({"status":"ok","mode":"demo","region":"mumbai_mmr"}, True),
    ({"status":"ok"}, False), ([], False), ("wrong server", False)
])
def test_health_identity(monkeypatch, data, expected):
    conn = Mock()
    response = conn.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(data).encode()
    monkeypatch.setattr(launcher.http.client, "HTTPConnection", lambda *a, **kw: conn)
    assert launcher.ready() is expected
    conn.close.assert_called_once()


def test_existing_and_busy(monkeypatch):
    browser = Mock()
    monkeypatch.setattr(launcher, "show_browser", browser)
    monkeypatch.setattr(launcher, "ready", lambda: True)
    assert launcher.main() == 0
    monkeypatch.setattr(launcher, "ready", lambda: False)
    monkeypatch.setattr(launcher, "port_available", lambda: False)
    with pytest.raises(RuntimeError, match="occupied"):
        launcher.main()
    browser.assert_called_once()


def test_wait_for_health(monkeypatch):
    server = SimpleNamespace(started=False, should_exit=False)
    monkeypatch.setattr(launcher.time, "sleep", lambda _: setattr(server, "started", True))
    health = Mock(side_effect=[False, True])
    browser = Mock()
    monkeypatch.setattr(launcher, "ready", health)
    monkeypatch.setattr(launcher, "show_browser", browser)
    launcher.wait_and_open(server)
    assert health.call_count == 2
    server.should_exit = True
    launcher.wait_and_open(server)
    browser.assert_called_once()


def test_install_is_local_only(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, "ENV", tmp_path / "unrelated")
    with pytest.raises(RuntimeError, match="outside"):
        launcher.install()


def test_pinned_requirements(monkeypatch, tmp_path):
    requirements = tmp_path / "requirements-demo.txt"
    requirements.write_text("uvicorn==0.30.1\n")
    monkeypatch.setattr(launcher, "REQUIREMENTS", requirements)
    monkeypatch.setattr(launcher.importlib.metadata, "version", lambda _: "0.30.1")
    assert launcher.requirements_met()
    monkeypatch.setattr(launcher.importlib.metadata, "version", lambda _: "0.29.0")
    assert not launcher.requirements_met()


def test_first_run_in_folder_with_spaces(monkeypatch, tmp_path):
    root = tmp_path / "My SafeRoute project"
    (root / "frontend").mkdir(parents=True)
    (root / "frontend/index.html").touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(launcher, "ROOT", root)
    monkeypatch.setattr(launcher, "ENV", root / ".venv")
    monkeypatch.setattr(launcher, "PYTHON", root / ".venv/Scripts/python.exe")
    monkeypatch.setattr(launcher, "ready", lambda: False)
    monkeypatch.setattr(launcher, "port_available", lambda: True)
    run, popen = Mock(), Mock()
    monkeypatch.setattr(launcher.subprocess, "run", run)
    monkeypatch.setattr(launcher.subprocess, "Popen", popen)
    popen.return_value.wait.return_value = 0
    assert launcher.main() == 0
    assert Path.cwd() == root
    assert run.call_args.args[0][-2:] == ["venv", str(root / ".venv")]
    assert popen.call_args.args[0][0] == str(launcher.PYTHON)
