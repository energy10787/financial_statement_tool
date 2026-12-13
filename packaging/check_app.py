"""Checks a packaged app: imports a made-up statement, then opens the window.

    cd backend && uv run python ../packaging/check_app.py "../dist/Budget Dashboard.exe"
"""

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx2 as httpx
from fpdf import FPDF

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.demo import checking_pdf  # noqa: E402

URL = "http://127.0.0.1:8765"


def check(app: str, *options: str) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data_dir:
        command = [app, "--data-dir", data_dir, "--port", "8765", *options]
        process = subprocess.Popen(command)
        try:
            wait_until_ready(process, Path(data_dir))
            page = httpx.get(URL)
            assert page.status_code == 200 and "<div id=\"root\">" in page.text, page.text
            for path in re.findall(r'(?:src|href)="(/[^"]+)"', page.text):
                kind = httpx.get(f"{URL}{path}").headers["content-type"]
                assert kind.startswith(("text/javascript", "text/css")), f"{path}: {kind}"
            pdf = checking_pdf(2026, 11, 10_000, [(3, "CITY ELECTRIC", -5_000)])
            response = httpx.post(f"{URL}/api/statements", files={"file": ("demo.pdf", pdf)})
            assert response.json()["status"] == "parsed", response.text
            # Parsers for one institution are found in a folder, which packaging could miss.
            response = httpx.post(
                f"{URL}/api/statements", files={"file": ("year-end.pdf", fidelity_pdf())}
            )
            assert response.json()["status"] == "parsed", response.text
            time.sleep(8)  # a window that cannot open ends the app
            assert process.poll() is None, log(Path(data_dir))
        finally:
            stop(process)


def fidelity_pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)
    lines = [
        "2025 YEAR-END INVESTMENT REPORT",
        "January 1, 2025 - December 31, 2025",
        "Account # X11-111111",
        "Brokerage services provided by Fidelity Brokerage Services LLC",
    ]
    for number, line in enumerate(lines):
        pdf.text(15, 20 + 8 * number, line)
    return bytes(pdf.output())


def wait_until_ready(process: subprocess.Popen, data_dir: Path) -> None:
    for _ in range(120):
        assert process.poll() is None, log(data_dir)
        try:
            httpx.get(f"{URL}/api/accounts")
            return
        except httpx.TransportError:
            time.sleep(0.5)
    raise AssertionError("The app did not start. " + log(data_dir))


def log(data_dir: Path) -> str:
    path = data_dir / "app.log"
    return path.read_text() if path.exists() else "It left no log."


def stop(process: subprocess.Popen) -> None:
    # A one-file app is a launcher and the app itself, so end both.
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)
    else:
        process.terminate()
    process.wait(timeout=20)


if __name__ == "__main__":
    check(sys.argv[1], "--no-window")
    print("The server works.")
    time.sleep(2)
    check(sys.argv[1])
    print("The window opens.")
