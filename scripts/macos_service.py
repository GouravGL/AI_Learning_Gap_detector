"""Manage the local Streamlit service in the signed-in macOS user's launchd domain."""
import argparse
import fcntl
import os
from pathlib import Path
import plistlib
import re
import signal
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "runtime" / "service"
LABEL = "org.sjcit.ai-learning-gap-detector"
DOMAIN = f"gui/{os.getuid()}"
JOB = f"{DOMAIN}/{LABEL}"
PLIST = STATE / f"{LABEL}.plist"
ENABLED = STATE / "running"
PORT = 8502
URL = f"http://127.0.0.1:{PORT}"


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=15)


def configuration():
    env = {"PYTHONUNBUFFERED": "1"}
    for name in ("LEARNING_GAP_DB", "LEARNING_GAP_OLLAMA_MODEL", "LEARNING_GAP_AI_PROVIDER", "LEARNING_GAP_DISABLE_GRAPH"):
        if name in os.environ:
            env[name] = os.environ[name]
    return {"Label": LABEL, "WorkingDirectory": str(ROOT),
            "ProgramArguments": [sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                                 "--server.address", "127.0.0.1", "--server.port", str(PORT),
                                 "--server.headless", "true"],
            "EnvironmentVariables": env,
            "KeepAlive": {"PathState": {str(ENABLED): True}}, "ThrottleInterval": 5,
            "StandardOutPath": str(STATE / "stdout.log"), "StandardErrorPath": str(STATE / "stderr.log")}


def job():
    result = run("/bin/launchctl", "print", JOB)
    if result.returncode:
        if "Could not find service" in result.stderr:
            return ""
        raise RuntimeError(result.stderr.strip() or "Cannot inspect the user launchd domain.")
    if f"path = {PLIST}\n" not in result.stdout:
        raise RuntimeError("Another project directory owns the registered service.")
    return result.stdout


def listener(port):
    result = run("/usr/sbin/lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN")
    return {int(line) for line in result.stdout.splitlines()}


def healthy():
    http = build_opener(ProxyHandler({}))
    try:
        with http.open(URL + "/_stcore/health", timeout=1) as health:
            if health.status != 200 or health.read(10) != b"ok":
                return False
        with http.open(URL + "/", timeout=1) as page:
            return page.status == 200
    except OSError:
        return False


def owned_legacy(pid):
    cwd = run("/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn").stdout
    if "n" + str(ROOT) not in cwd.splitlines():
        return False
    cmd = run("/bin/ps", "-ww", "-p", str(pid), "-o", "command=").stdout
    # Match only the original launcher or an explicit run of this checkout's entry point.
    return bool(re.search(r"(?:^|\s)(?:-m\s+streamlit|\S*/streamlit)\s+run\s+(?:app\.py|"
                          + re.escape(str(ROOT / "app.py")) + r")(?:\s|$)", cmd))


def wait_until(check, message, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(.25)
    raise RuntimeError(message)


def start():
    info = job()
    if not info:
        # First prove launchd can register the job without competing for the live port.
        ENABLED.unlink(missing_ok=True)
        temp = PLIST.with_suffix(".tmp")
        temp.write_bytes(plistlib.dumps(configuration()))
        temp.replace(PLIST)
        result = run("/bin/launchctl", "bootstrap", DOMAIN, str(PLIST))
        if result.returncode:
            raise RuntimeError(result.stderr.strip() + "\nRun the launcher in your signed-in macOS Terminal.")
        info = job()
    managed = re.search(r"^\s*pid = (\d+)$", info, re.M)
    managed_pid = int(managed[1]) if managed else None
    for port in (PORT, 8501, 8503):
        for pid in listener(port):
            if pid == managed_pid:
                continue
            if owned_legacy(pid):
                os.kill(pid, signal.SIGTERM)
                wait_until(lambda: pid not in listener(port), f"Old listener on {port} is still running.")
            elif port == PORT:
                raise RuntimeError(f"Port {PORT} belongs to unmanaged PID {pid}. Ownership could not be verified.")
    ENABLED.touch(mode=0o600)
    if not managed_pid:
        result = run("/bin/launchctl", "kickstart", JOB)
        if result.returncode:
            raise RuntimeError(result.stderr.strip())

    def ready():
        match = re.search(r"^\s*pid = (\d+)$", job(), re.M)
        return match and int(match[1]) in listener(PORT) and healthy()
    wait_until(ready, f"Startup did not reach health. See {STATE}/stderr.log.")
    print("Running", URL, "PID", *listener(PORT))


def stop():
    info = job()
    if info:
        pid = re.search(r"^\s*pid = (\d+)$", info, re.M)
        ENABLED.unlink(missing_ok=True)
        result = run("/bin/launchctl", "bootout", JOB)
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        wait_until(lambda: not job() and (not pid or int(pid[1]) not in listener(PORT)),
                   "The service is still unloading.")
    print("Managed service stopped.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="start", choices=["start", "stop", "restart", "status"])
    action = parser.parse_args().action
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "control.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == "status":
            info = job()
            pids = listener(PORT)
            pid = re.search(r"^\s*pid = (\d+)$", info, re.M)
            managed = bool(pid and int(pid[1]) in pids)
            print(f"{'Managed' if managed else 'Unmanaged' if pids else 'Stopped'} | {URL} | "
                  f"PID {sorted(pids)} | HTTP {'healthy' if healthy() else 'unavailable'} | logs {STATE}")
            return
        if action in ("stop", "restart"):
            stop()
        if action in ("start", "restart"):
            start()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
