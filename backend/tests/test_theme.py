from fastapi.testclient import TestClient

from app.api import create_app


def test_theme_is_remembered_after_a_restart(client, tmp_path):
    assert '"auto"' in client.get("/api/theme.js").text
    for theme in ("light", "dark"):
        assert client.put("/api/theme", json={"theme": theme}).status_code == 204

    with TestClient(create_app(tmp_path), base_url="http://localhost") as restarted:
        assert '"dark"' in restarted.get("/api/theme.js").text


def test_only_known_themes_are_accepted(client):
    assert client.put("/api/theme", json={"theme": '"; alert(1)'}).status_code == 422
    assert '"auto"' in client.get("/api/theme.js").text
