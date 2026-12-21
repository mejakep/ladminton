import os
import tempfile

import pytest

# app.py builds a module-level app on import, so point it at a throwaway DB first.
os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "import.db"))

from app import create_app  # noqa: E402


@pytest.fixture
def make_app(tmp_path):
    def _make(**config):
        return create_app({
            "DB_PATH": str(tmp_path / "test.db"),
            "TESTING": True,
            "APP_PASSWORD": None,
            "FAILED_LOGIN_DELAY": 0,
            **config,
        })

    return _make


@pytest.fixture
def client(make_app):
    return make_app().test_client()


@pytest.fixture
def add_score(client):
    def _add(**overrides):
        payload = {
            "curtain_players": "JP/JH",
            "door_players": "DJ/JS",
            "curtain_score": 21,
            "door_score": 15,
            **overrides,
        }
        response = client.post("/api/scores", json=payload)
        assert response.status_code == 201, response.get_json()
        return response.get_json()["id"]

    return _add
