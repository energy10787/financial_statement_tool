import pytest
from fastapi.testclient import TestClient

from app.api import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://localhost") as client:
        yield client


@pytest.fixture
def upload(client):
    def _upload(content: bytes, filename: str = "statement.pdf"):
        return client.post("/api/statements", files={"file": (filename, content)})

    return _upload
