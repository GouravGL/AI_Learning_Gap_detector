import plistlib
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS service controls")


def test_launch_configuration():
    from scripts import macos_service as service
    config = plistlib.loads(plistlib.dumps(service.configuration()))
    assert config["WorkingDirectory"] == str(service.ROOT)
    assert config["ProgramArguments"][0] == sys.executable
    assert config["ProgramArguments"][3:5] == ["run", str(service.ROOT / "app.py")]
    assert config["KeepAlive"]["PathState"] == {str(service.ENABLED): True}
    assert config["ProgramArguments"][8] == "8502"


def test_start_stop_restart_and_duplicate_start(tmp_path, monkeypatch):
    from scripts import macos_service as service
    monkeypatch.setattr(service, "PLIST", tmp_path / "service.plist")
    monkeypatch.setattr(service, "ENABLED", tmp_path / "running")
    state = {"loaded": False, "pid": None}
    calls = []
    def launchctl(_, action, *args):
        calls.append(action)
        if action == "bootstrap":
            state["loaded"] = True
        elif action == "kickstart":
            state["pid"] = 177
        elif action == "bootout":
            state.update(loaded=False, pid=None)
        return SimpleNamespace(returncode=0, stderr="")
    monkeypatch.setattr(service, "run", launchctl)
    monkeypatch.setattr(service, "job", lambda: f"loaded\npid = {state['pid']}\n" if state["loaded"] else "")
    monkeypatch.setattr(service, "listener", lambda port: {177} if port == 8502 and state["pid"] else set())
    monkeypatch.setattr(service, "healthy", lambda: True)
    service.start()
    service.start()
    service.stop()
    service.start()
    assert calls == ["bootstrap", "kickstart", "bootout", "bootstrap", "kickstart"]


def test_bootstrap_failure_preserves_existing_listener(tmp_path, monkeypatch):
    from scripts import macos_service as service
    monkeypatch.setattr(service, "PLIST", tmp_path / "service.plist")
    monkeypatch.setattr(service, "ENABLED", tmp_path / "running")
    monkeypatch.setattr(service, "job", lambda: "")
    monkeypatch.setattr(service, "run", lambda *_: SimpleNamespace(returncode=5, stderr="bootstrap denied"))
    monkeypatch.setattr(service, "listener", lambda *_: pytest.fail("migration started before registration"))
    with pytest.raises(RuntimeError, match="bootstrap denied"):
        service.start()
