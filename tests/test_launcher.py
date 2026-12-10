import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_launcher_prefers_usable_python_312(tmp_path, monkeypatch):
    monkeypatch.delenv("LEARNING_GAP_PYTHON", raising=False)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    (tmp_path / "start_macos.sh").write_bytes((ROOT / "start_macos.sh").read_bytes())
    for directory, check_status in [(".venv-py312", 1), (".venv", 1), (".venv-clean", 0)]:
        interpreter = tmp_path / directory / "bin" / "python"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text(f'''#!/bin/sh
case "$1" in
    scripts/check_python.py) exit {check_status} ;;
    -c) echo "$0" ;;
esac
''')
        interpreter.chmod(0o755)
    launch = subprocess.run(["sh", "start_macos.sh", "--print-python"], cwd=tmp_path,
                            capture_output=True, text=True, check=True)
    assert launch.stdout.strip() == ".venv-clean/bin/python"


def test_launcher_explicit_interpreter_fails_closed(monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_PYTHON", "/missing/learning-gap-python")
    launch = subprocess.run(["sh", "start_macos.sh", "--print-python"], cwd=ROOT,
                            capture_output=True, text=True)
    assert launch.returncode == 1 and not launch.stdout
    assert "LEARNING_GAP_PYTHON must point" in launch.stderr


@pytest.mark.parametrize("settings,message", [
    ({}, "Configure persistent PostgreSQL"),
    ({"DATABASE_URL":"postgresql://example.invalid/learning"}, "Configure a unique random"),
    ({"DATABASE_URL":"postgresql://example.invalid/learning","STREAMLIT_SERVER_COOKIE_SECRET":"short"},
     "must contain at least 32 characters"),
])
def test_production_launcher_rejects_missing_or_weak_configuration(settings, message):
    env = {k:v for k,v in os.environ.items() if k not in ("DATABASE_URL","STREAMLIT_SERVER_COOKIE_SECRET")}
    launch = subprocess.run(["sh", "deployment/start.sh"], cwd=ROOT, env=env | settings,
                            capture_output=True, text=True)
    assert launch.returncode != 0 and message in launch.stderr
