"""Start the budget dashboard: python3 main.py

Runs the API on http://127.0.0.1:8750 and the web app on http://127.0.0.1:5173.
Press Ctrl+C to stop both.
"""

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def main() -> None:
    for tool in ("uv", "npm"):
        if shutil.which(tool) is None:
            sys.exit(f"{tool} is not installed. Install it with: brew install {'node' if tool == 'npm' else tool}")
    if not (FRONTEND / "node_modules").exists():
        subprocess.run(["npm", "ci"], cwd=FRONTEND, check=True)

    # uv installs any missing Python packages before it starts the API.
    processes = [
        subprocess.Popen(
            ["uv", "run", "uvicorn", "app.api:create_app", "--factory",
             "--host", "127.0.0.1", "--port", "8750", "--reload", "--reload-dir", "app"],
            cwd=BACKEND,
        ),
        subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND),
    ]
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.wait()


if __name__ == "__main__":
    main()
