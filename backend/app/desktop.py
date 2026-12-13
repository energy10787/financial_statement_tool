"""Runs the dashboard as a desktop app, in its own window. The README explains how to build it.

The web app has to be built first, because there is no Vite server here.
"""

import argparse
import logging
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from app.api import create_app

APP_NAME = "Budget Dashboard"


def default_data_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path.home() / ".local" / "share" / APP_NAME


def web_dir() -> Path:
    """The built web app, which PyInstaller unpacks beside the code."""
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled) / "web"
    return Path(__file__).resolve().parents[2] / "frontend" / "dist"


def start_server(data_dir: Path, port: int) -> tuple[uvicorn.Server, threading.Thread, str]:
    # There is no console to log to, so uvicorn must not set up its own logging.
    config = uvicorn.Config(
        create_app(data_dir, web_dir()), host="127.0.0.1", port=port, log_config=None
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("The dashboard's server could not start.")
        time.sleep(0.05)
    actual_port = server.servers[0].sockets[0].getsockname()[1]
    return server, thread, f"http://127.0.0.1:{actual_port}"


def show_window(url: str) -> None:
    import webview
    from webview.guilib import initialize

    # Without Microsoft's WebView2, Windows falls back to Internet Explorer, which cannot
    # run the dashboard.
    if sys.platform == "win32" and initialize().renderer == "mshtml":
        import ctypes

        webbrowser.open(url)
        ctypes.windll.user32.MessageBoxW(
            None, "The dashboard is open in your browser. Click OK to close it.", APP_NAME, 0
        )
        return
    webview.settings["ALLOW_DOWNLOADS"] = True  # to save statement reports
    webview.create_window(APP_NAME, url, width=1200, height=850)
    webview.start()


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the budget dashboard as a desktop app.")
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--port", type=int, default=0, help="by default, any free port")
    parser.add_argument("--no-window", action="store_true", help="only run the server")
    args = parser.parse_args()

    data_dir = args.data_dir or default_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=data_dir / "app.log", filemode="w", level=logging.WARNING)
    try:
        server, thread, url = start_server(data_dir, args.port)
        if args.no_window:
            thread.join()
        else:
            show_window(url)
            server.should_exit = True
            thread.join(timeout=5)
    except Exception:
        logging.exception("The app could not run")
        raise


if __name__ == "__main__":
    main()
