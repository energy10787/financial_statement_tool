import urllib.request

from app import desktop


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
