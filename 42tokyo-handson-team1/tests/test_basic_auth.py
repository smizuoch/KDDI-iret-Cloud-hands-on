"""
Cloud Run 上だけでかけるベーシック認証のテスト（運営用）。

実行方法: pytest tests/test_basic_auth.py
"""
import base64
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import routes  # noqa: E402

USER = "handson"
PASSWORD = "test-password"


def _auth(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture
def make_client(monkeypatch):
    def _make(user=None, password=None, k_service=None):
        for name, value in (
            ("BASIC_AUTH_USER", user),
            ("BASIC_AUTH_PASSWORD", password),
            ("K_SERVICE", k_service),
        ):
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        from app import create_app

        return create_app().test_client()

    return _make


def test_local_without_settings_is_open(make_client):
    r = make_client().get("/")
    assert r.status_code == 200


def test_cloud_run_without_settings_is_closed(make_client):
    r = make_client(k_service="handson42-team1").get("/")
    assert r.status_code == 503


def test_only_one_setting_is_closed(make_client):
    r = make_client(user=USER).get("/")
    assert r.status_code == 503
    assert USER not in r.get_data(as_text=True)


def test_no_header_returns_401_with_challenge(make_client):
    r = make_client(user=USER, password=PASSWORD).get("/")
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == 'Basic realm="42Tokyo handson"'


def test_wrong_password_returns_401(make_client):
    r = make_client(user=USER, password=PASSWORD).get("/", headers=_auth(USER, "wrong"))
    assert r.status_code == 401


def test_wrong_user_returns_401(make_client):
    r = make_client(user=USER, password=PASSWORD).get("/", headers=_auth("someone", PASSWORD))
    assert r.status_code == 401


@pytest.mark.parametrize("header", ["Bearer x", "Basic !!!"])
def test_malformed_header_returns_401(make_client, header):
    r = make_client(user=USER, password=PASSWORD).get("/", headers={"Authorization": header})
    assert r.status_code == 401


def test_correct_credentials_pass(make_client, monkeypatch):
    client = make_client(user=USER, password=PASSWORD, k_service="handson42-team1")
    assert client.get("/", headers=_auth(USER, PASSWORD)).status_code == 200

    monkeypatch.setattr(routes, "run_agent", lambda msg, hist: ("こんにちは", []))
    r = client.post("/api/chat", json={"message": "おすすめは？"}, headers=_auth(USER, PASSWORD))
    assert r.status_code == 200


def test_static_is_protected(make_client):
    r = make_client(user=USER, password=PASSWORD).get("/static/css/style.css")
    assert r.status_code == 401


def test_deploy_passes_basic_auth_secrets():
    text = (ROOT / ".github/workflows/deploy.yml").read_text()
    assert "FLASK_SECRET_KEY=FLASK_SECRET_KEY:latest" in text
    assert "BASIC_AUTH_USER=BASIC_AUTH_USER:latest" in text
    # パスワードはチームごとの Secret（BASIC_AUTH_PASSWORD_handson42-team1〜6）から読む（12/10）
    assert "BASIC_AUTH_PASSWORD=BASIC_AUTH_PASSWORD_${{ vars.CLOUD_RUN_SERVICE }}:latest" in text
