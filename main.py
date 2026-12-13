"""Start the budget dashboard: python3 main.py

Runs the API on http://127.0.0.1:8750 and the web app on http://127.0.0.1:5173.
Press Ctrl+C to stop both.
"""

import errno
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
PORTS = (8750, 5173)
STOP_SECONDS = 5  # how long the servers get to stop by themselves


def main() -> None:
    for tool in ("uv", "npm"):
        if shutil.which(tool) is None:
            sys.exit(f"{tool} is not installed. Install it with: brew install {'node' if tool == 'npm' else tool}")
    for port in PORTS:
        if is_in_use(port):
            sys.exit(
                f"Port {port} is already in use. If the dashboard is open in another terminal, use "
                f"that one, or stop it with Ctrl+C.\nIf it was left running, stop it with:\n"
                f"  lsof -ti tcp:{port} -sTCP:LISTEN | xargs kill -9"
            )
    if not (FRONTEND / "node_modules").exists():
        subprocess.run(["npm", "ci"], cwd=FRONTEND, check=True)

    # End the servers too if the terminal is closed or this script is told to stop.
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: sys.exit())

    processes: list[subprocess.Popen] = []
    try:
        # uv installs any missing Python packages before it starts the API.
        processes.append(start(
            ["uv", "run", "uvicorn", "app.api:create_app", "--factory",
             "--host", "127.0.0.1", "--port", "8750", "--reload", "--reload-dir", "app"],
            BACKEND,
        ))
        processes.append(start(["npm", "run", "dev"], FRONTEND))
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop(processes)


def is_in_use(port: int) -> bool:
    with socket.socket() as connection:
        connection.settimeout(1)
        # A server that is stuck may not answer at all, which is not a refusal.
        return connection.connect_ex(("127.0.0.1", port)) != errno.ECONNREFUSED


def start(command: list[str], folder: Path) -> subprocess.Popen:
    # Each server starts processes of its own. In a separate group they can be ended
    # together, and Ctrl+C only reaches this script. Uvicorn can get stuck if it is told to
    # stop twice, which happened when Ctrl+C reached it directly and through uv.
    environment = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    return subprocess.Popen(
        command, cwd=folder, env=environment, stdin=subprocess.DEVNULL, start_new_session=True
    )


def stop(processes: list[subprocess.Popen]) -> None:
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):  # do not interrupt the cleanup
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_IGN)
    for process in processes:
        process.terminate()
    deadline = time.monotonic() + STOP_SECONDS
    for process in processes:
        try:
            process.wait(timeout=max(deadline - time.monotonic(), 0.1))
        except subprocess.TimeoutExpired:
            pass
    for process in processes:
        if hasattr(os, "killpg"):
            try:
                os.killpg(process.pid, signal.SIGKILL)  # whatever is left in the group
            except (ProcessLookupError, PermissionError):  # nothing is
                pass
        else:
            process.kill()
        process.wait()


if __name__ == "__main__":
    main()
