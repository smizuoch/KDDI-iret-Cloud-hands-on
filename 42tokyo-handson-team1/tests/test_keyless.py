"""
キーレス（API キーを使わず、gcloud でログインした権限で Vertex AI 経由で Gemini を呼ぶ）
の設定を確かめるテスト（運営用）。

実行方法: pytest tests/test_keyless.py
"""
import os
import subprocess
import sys
from pathlib import Path

import google.auth.exceptions
import pytest
from google.genai import errors as genai_errors

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import agent, routes  # noqa: E402


def test_get_client_uses_vertexai_global(monkeypatch):
    calls = []
    monkeypatch.setattr(agent.genai, "Client", lambda **kw: calls.append(kw) or object())
    monkeypatch.setattr(agent, "_client", None)
    agent.get_client()
    assert calls == [{"vertexai": True, "location": "global"}]


def test_get_client_is_created_once(monkeypatch):
    calls = []
    monkeypatch.setattr(agent.genai, "Client", lambda **kw: calls.append(kw) or object())
    monkeypatch.setattr(agent, "_client", None)
    assert agent.get_client() is agent.get_client()
    assert len(calls) == 1


def test_import_does_not_need_api_key_or_project():
    env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_CLOUD_PROJECT")}
    r = subprocess.run(
        [sys.executable, "-c", "import app.agent"], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr



@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    for name in ("BASIC_AUTH_USER", "BASIC_AUTH_PASSWORD", "K_SERVICE"):
        monkeypatch.delenv(name, raising=False)
    from app import create_app

    return create_app().test_client()


def test_chat_works_without_gemini_api_key(client, monkeypatch):
    monkeypatch.setattr(routes, "run_agent", lambda msg, hist: ("こんにちは", []))
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    assert r.status_code == 200
    assert r.get_json()["reply"] == "こんにちは"


def test_not_logged_in_shows_gcloud_login_hint(client, monkeypatch):
    def boom(msg, hist):
        raise google.auth.exceptions.DefaultCredentialsError("no adc")

    monkeypatch.setattr(routes, "run_agent", boom)
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    assert r.status_code == 503
    assert "gcloud auth application-default login" in r.get_json()["error"]


def test_permission_error_mentions_role_not_api_key(client, monkeypatch):
    def boom(msg, hist):
        raise genai_errors.ClientError(
            403, {"error": {"code": 403, "message": "denied", "status": "PERMISSION_DENIED"}}
        )

    monkeypatch.setattr(routes, "run_agent", boom)
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    err = r.get_json()["error"]
    assert r.status_code == 503
    assert "GEMINI_API_KEY" not in err
    assert "Agent Platform ユーザー" in err


def test_env_sample_has_project_and_no_api_key():
    text = (ROOT / "env.sample").read_text()
    assert "GEMINI_API_KEY" not in text
    assert "GOOGLE_CLOUD_PROJECT=" in text


def test_deploy_does_not_pass_gemini_api_key():
    text = (ROOT / ".github/workflows/deploy.yml").read_text()
    assert "GEMINI_API_KEY" not in text
    assert "FLASK_SECRET_KEY=FLASK_SECRET_KEY:latest" in text


def test_deploy_passes_google_cloud_project():
    text = (ROOT / ".github/workflows/deploy.yml").read_text()
    assert '--set-env-vars "GOOGLE_CLOUD_PROJECT=${{ vars.GCP_PROJECT_ID }}"' in text


def test_dockerfile_last_stage_is_for_cloud_run():
    stages = [l for l in (ROOT / "Dockerfile").read_text().splitlines() if l.startswith("FROM ")]
    assert any(l.endswith(" AS local") for l in stages)
    assert not stages[-1].endswith(" AS local")


def test_expired_login_shows_relogin_hint(client, monkeypatch):
    def boom(msg, hist):
        raise google.auth.exceptions.RefreshError("invalid_grant")

    monkeypatch.setattr(routes, "run_agent", boom)
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    assert r.status_code == 503
    assert "gcloud auth application-default login" in r.get_json()["error"]


def _isolated_gcloud(monkeypatch, tmp_path, adc=None):
    """本物の genai.Client を、空の（または偽の ADC だけがある）gcloud 設定で動かす。"""
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path))
    monkeypatch.setenv("NO_GCE_CHECK", "True")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    for k in ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT", "GOOGLE_CLOUD_QUOTA_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    if adc is not None:
        (tmp_path / "application_default_credentials.json").write_text(adc)
    monkeypatch.setattr(agent, "_client", None)


def test_real_client_without_login_shows_login_hint(client, monkeypatch, tmp_path):
    _isolated_gcloud(monkeypatch, tmp_path)
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    assert r.status_code == 503
    assert "gcloud auth application-default login" in r.get_json()["error"]


def test_real_client_without_project_shows_env_hint(client, monkeypatch, tmp_path):
    fake_adc = '{"type": "authorized_user", "client_id": "x", "client_secret": "y", "refresh_token": "z"}'
    _isolated_gcloud(monkeypatch, tmp_path, adc=fake_adc)
    r = client.post("/api/chat", json={"message": "おすすめは？"})
    assert r.status_code == 503
    assert "GOOGLE_CLOUD_PROJECT" in r.get_json()["error"]
