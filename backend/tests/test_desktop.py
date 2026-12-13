import mimetypes
import urllib.request

from fastapi.testclient import TestClient

from app import desktop
from app.api import create_app


def test_server_hands_out_the_web_app_and_the_api(tmp_path, monkeypatch):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("the web app")
    monkeypatch.setattr(desktop, "web_dir", lambda: web)

    server, thread, url = desktop.start_server(tmp_path / "data", port=0)
    try:
        assert urllib.request.urlopen(url).read() == b"the web app"
        assert urllib.request.urlopen(f"{url}/api/accounts").read() == b"[]"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
    assert not thread.is_alive()


def test_scripts_have_the_right_type_whatever_windows_says(tmp_path, monkeypatch):
    web = tmp_path / "web"
    web.mkdir()
    (web / "app.js").write_text("1")
    monkeypatch.setattr(mimetypes, "_db", mimetypes.MimeTypes())
    mimetypes.add_type("text/plain", ".js")

    with TestClient(create_app(tmp_path, web), base_url="http://localhost") as client:
        assert client.get("/app.js").headers["content-type"].startswith("text/javascript")
