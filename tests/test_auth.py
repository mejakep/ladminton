import os

import pytest

from app import load_secret_key

PASSWORD = "correct horse battery staple"


@pytest.fixture
def locked(make_app):
    return make_app(APP_PASSWORD=PASSWORD, SECRET_KEY="test-secret").test_client()


def login(client, password=PASSWORD, next_url=None):
    data = {"password": password}
    if next_url is not None:
        data["next"] = next_url
    return client.post("/login", data=data)


def test_pages_redirect_to_login(locked):
    response = locked.get("/history?x=1")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login?next=/history?x%3D1"


def test_api_returns_401(locked):
    assert locked.get("/api/scores").status_code == 401
    assert locked.post("/api/scores", json={}).status_code == 401
    assert locked.delete("/api/scores/1").status_code == 401


def test_login_page_and_static_are_public(locked):
    assert locked.get("/login").status_code == 200
    assert locked.get("/static/style.css").status_code == 200


def test_wrong_password(locked):
    response = login(locked, "nope")
    assert response.status_code == 401
    assert b"Wrong password" in response.data
    assert locked.get("/api/scores").status_code == 401


def test_login_sets_long_lived_cookie(locked):
    response = login(locked, next_url="/history")
    assert response.status_code == 302
    assert response.headers["Location"] == "/history"
    cookie = response.headers["Set-Cookie"]
    assert "ladminton_session=" in cookie
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Expires=" in cookie
    assert locked.get("/api/scores").status_code == 200


@pytest.mark.parametrize("next_url", ["https://evil.example", "//evil.example", "/\\evil.example"])
def test_login_never_redirects_off_site(locked, next_url):
    assert login(locked, next_url=next_url).headers["Location"] == "/"


def test_changing_password_logs_everyone_out(make_app, tmp_path):
    client = make_app(APP_PASSWORD=PASSWORD, SECRET_KEY="test-secret").test_client()
    login(client)
    cookie = client.get_cookie("ladminton_session").value

    other = make_app(APP_PASSWORD="a new password", SECRET_KEY="test-secret").test_client()
    other.set_cookie("ladminton_session", cookie)
    assert other.get("/api/scores").status_code == 401


def test_no_password_means_no_login(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/scores").status_code == 200


def test_secret_key_is_created_once_and_reused(tmp_path):
    path = tmp_path / "secret_key"
    first = load_secret_key(str(path))
    assert len(first) == 64
    assert load_secret_key(str(path)) == first
    assert oct(os.stat(path).st_mode)[-3:] == "600"
    assert os.listdir(tmp_path) == ["secret_key"]  # no temp files left behind
