"""
どんな状況でも3秒以内に表示する要件を検証する表示レスポンス速度テスト。

実行方法:
  pytest tests/test_response_speed.py -v
  pytest tests/test_response_speed.py -v -s  # 各シナリオの実測時間を表示
"""
import base64
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import google.auth.exceptions
import pytest
from google.genai import errors as genai_errors
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import agent, create_app, db, routes  # noqa: E402

RESPONSE_LIMIT_SEC = 3.0


def _measure(fn):
    start = time.perf_counter()
    result = fn()
    elapsed = time.perf_counter() - start
    return result, elapsed


def _assert_within_limit(label, elapsed, limit=RESPONSE_LIMIT_SEC):
    print(f"[response-speed] {label}: {elapsed * 1000:.2f} ms (limit: {limit * 1000:.0f} ms)")
    assert elapsed <= limit, f"{label}: 応答時間 {elapsed:.4f}s が上限 {limit:.1f}s を超えました"


def _basic_auth_header(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _clear_auth_env(monkeypatch):
    for name in ("BASIC_AUTH_USER", "BASIC_AUTH_PASSWORD", "K_SERVICE"):
        monkeypatch.delenv(name, raising=False)


def _fetch_http(url):
    with urllib.request.urlopen(url, timeout=RESPONSE_LIMIT_SEC + 2.0) as resp:
        return resp.status, resp.read().decode("utf-8")


@pytest.fixture
def isolated_db(monkeypatch, tmp_path):
    """テスト用の分離された SQLite DB を用意する。"""
    db_path = tmp_path / "products.db"
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()
    return db_path


@pytest.fixture
def app_client(monkeypatch, isolated_db):
    _clear_auth_env(monkeypatch)
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def live_server_url(monkeypatch, isolated_db):
    """Dockerfile と同様のマルチスレッド構成でローカル HTTP サーバを起動する。"""
    _clear_auth_env(monkeypatch)
    app = create_app()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_index_page_within_limit(app_client):
    resp, elapsed = _measure(lambda: app_client.get("/"))
    assert resp.status_code == 200
    assert "商品一覧" in resp.get_data(as_text=True)
    _assert_within_limit("GET / (TestClient)", elapsed)


def test_chat_page_within_limit(app_client):
    resp, elapsed = _measure(lambda: app_client.get("/chat"))
    assert resp.status_code == 200
    assert "AIお土産おすすめコンシェルジュ" in resp.get_data(as_text=True)
    _assert_within_limit("GET /chat (TestClient)", elapsed)


@pytest.mark.parametrize(
    ("path", "expected_text"),
    [
        ("/", "商品一覧"),
        ("/chat", "AIお土産おすすめコンシェルジュ"),
        ("/static/css/style.css", "--color-primary"),
        ("/static/js/chat.js", "/api/chat"),
    ],
)
def test_live_http_pages_and_static_assets_within_limit(live_server_url, path, expected_text):
    (status, body), elapsed = _measure(lambda: _fetch_http(f"{live_server_url}{path}"))
    assert status == 200
    assert expected_text in body
    _assert_within_limit(f"GET {path} (HTTP)", elapsed)


def test_cold_start_db_init_and_index_within_limit(monkeypatch, tmp_path):
    """DB ファイル未作成の初回起動状態から初期化・商品一覧表示までが3秒以内であること。"""
    _clear_auth_env(monkeypatch)
    db_path = tmp_path / "cold_products.db"
    monkeypatch.setattr(db, "DB_PATH", db_path)
    assert not db_path.exists()

    def _cold_boot_and_render():
        db.init_db()
        client = create_app().test_client()
        return client.get("/")

    resp, elapsed = _measure(_cold_boot_and_render)
    assert resp.status_code == 200
    assert "商品一覧" in resp.get_data(as_text=True)
    _assert_within_limit("Cold DB init + GET /", elapsed)


def test_index_page_with_large_product_catalog_within_limit(app_client, isolated_db):
    """商品件数が大量（1,000件）ある状況でも商品一覧表示が3秒以内であること。"""
    conn = db.get_connection()
    conn.executemany(
        """
        INSERT INTO products
            (id, name, category, price, stock, individually_wrapped, allergens, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                f"bulk-{i}",
                f"テスト商品{i}",
                "和菓子" if i % 2 == 0 else "洋菓子",
                500 + (i % 20) * 100,
                i % 15,
                i % 2,
                json.dumps(["卵"] if i % 3 == 0 else [], ensure_ascii=False),
                f"大量データテスト用の商品説明 {i}",
            )
            for i in range(1000)
        ],
    )
    conn.commit()
    conn.close()

    resp, elapsed = _measure(lambda: app_client.get("/"))
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "テスト商品0" in body
    assert "テスト商品999" in body
    _assert_within_limit("GET / (1,000+ products)", elapsed)


@pytest.mark.parametrize(
    ("label", "env_vars", "headers", "expected_status"),
    [
        (
            "BasicAuth 認証成功",
            {"BASIC_AUTH_USER": "handson", "BASIC_AUTH_PASSWORD": "secret", "K_SERVICE": "team1"},
            _basic_auth_header("handson", "secret"),
            200,
        ),
        (
            "BasicAuth パスワード不一致 (401)",
            {"BASIC_AUTH_USER": "handson", "BASIC_AUTH_PASSWORD": "secret", "K_SERVICE": "team1"},
            _basic_auth_header("handson", "wrong"),
            401,
        ),
        (
            "BasicAuth ヘッダなし (401)",
            {"BASIC_AUTH_USER": "handson", "BASIC_AUTH_PASSWORD": "secret", "K_SERVICE": "team1"},
            {},
            401,
        ),
        (
            "Cloud Run 認証設定不備 (503)",
            {"K_SERVICE": "team1"},
            {},
            503,
        ),
    ],
)
def test_basic_auth_states_within_limit(
    monkeypatch, isolated_db, label, env_vars, headers, expected_status
):
    _clear_auth_env(monkeypatch)
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)
    client = create_app().test_client()

    resp, elapsed = _measure(lambda: client.get("/", headers=headers))
    assert resp.status_code == expected_status
    _assert_within_limit(label, elapsed)


def test_concurrent_requests_within_limit(live_server_url):
    """8スレッド並列アクセス下でも全リクエストが3秒以内に表示完了すること。"""
    workers = 8
    total_requests = 16
    paths = ["/" if i % 2 == 0 else "/chat" for i in range(total_requests)]
    barrier = threading.Barrier(workers)

    def _request_one(index, path):
        if index < workers:
            barrier.wait(timeout=5)
        (status, body), elapsed = _measure(lambda: _fetch_http(f"{live_server_url}{path}"))
        return path, status, len(body), elapsed

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(_request_one, range(total_requests), paths))

    max_elapsed = max(r[3] for r in results)
    for path, status, body_len, elapsed in results:
        assert status == 200
        assert body_len > 0
        assert elapsed <= RESPONSE_LIMIT_SEC, (
            f"並列リクエスト {path}: {elapsed:.4f}s > {RESPONSE_LIMIT_SEC:.1f}s"
        )
    _assert_within_limit(f"Concurrent {total_requests} requests ({workers} threads) max", max_elapsed)


def test_chat_api_normal_and_reset_within_limit(app_client, monkeypatch):
    monkeypatch.setattr(routes, "run_agent", lambda msg, hist: ("おすすめは抹茶クッキーです。", hist + [{"role": "user", "content": msg}]))

    chat_resp, chat_elapsed = _measure(
        lambda: app_client.post("/api/chat", json={"message": "おすすめは？"})
    )
    assert chat_resp.status_code == 200
    assert chat_resp.get_json()["reply"] == "おすすめは抹茶クッキーです。"
    _assert_within_limit("POST /api/chat (normal)", chat_elapsed)

    reset_resp, reset_elapsed = _measure(lambda: app_client.post("/api/chat/reset"))
    assert reset_resp.status_code == 200
    assert reset_resp.get_json() == {"ok": True}
    _assert_within_limit("POST /api/chat/reset", reset_elapsed)


def test_chat_api_with_tool_calling_loop_within_limit(app_client, monkeypatch):
    """Function Calling（search_gifts 実行＋SQLite 検索）を伴う応答が3秒以内であること。"""
    call_count = 0

    def fake_generate_content(**kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            part = SimpleNamespace(
                function_call=SimpleNamespace(
                    name="search_gifts",
                    args={"allergens": ["卵"], "budget": 2000, "limit": 3},
                ),
                text=None,
            )
        else:
            part = SimpleNamespace(
                function_call=None,
                text="卵不使用のご予算内のお土産をご案内します。",
            )
        return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate_content))
    monkeypatch.setattr(agent, "get_client", lambda: fake_client)

    resp, elapsed = _measure(
        lambda: app_client.post("/api/chat", json={"message": "卵アレルギーで2000円以内のおすすめは？"})
    )
    assert resp.status_code == 200
    assert "卵不使用" in resp.get_json()["reply"]
    assert call_count == 2
    _assert_within_limit("POST /api/chat (Function Calling + DB)", elapsed)


def test_chat_api_with_long_history_within_limit(app_client, monkeypatch):
    """長い会話履歴（50往復・100メッセージ）を保持した状態でも3秒以内に応答すること。"""
    long_history = []
    for i in range(50):
        long_history.append({"role": "user", "content": f"質問{i}: " + "お土産を探しています。" * 10})
        long_history.append({"role": "assistant", "content": f"回答{i}: " + "おすすめ商品をご紹介します。" * 10})

    with app_client.session_transaction() as sess:
        sess["history"] = long_history

    def fake_generate_content(**kwargs):
        part = SimpleNamespace(function_call=None, text="履歴を踏まえたご提案です。")
        return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate_content))
    monkeypatch.setattr(agent, "get_client", lambda: fake_client)

    resp, elapsed = _measure(
        lambda: app_client.post("/api/chat", json={"message": "他にもありますか？"})
    )
    assert resp.status_code == 200
    assert resp.get_json()["reply"] == "履歴を踏まえたご提案です。"
    _assert_within_limit("POST /api/chat (100-message history)", elapsed)


@pytest.mark.parametrize(
    ("label", "payload", "error_to_raise", "expected_status"),
    [
        ("空メッセージ (400)", {"message": "   "}, None, 400),
        (
            "プロジェクト未設定 (503)",
            {"message": "おすすめは？"},
            agent.ProjectNotConfiguredError("missing project"),
            503,
        ),
        (
            "未ログイン ADC 不在 (503)",
            {"message": "おすすめは？"},
            google.auth.exceptions.DefaultCredentialsError("no adc"),
            503,
        ),
        (
            "認証期限切れ (503)",
            {"message": "おすすめは？"},
            google.auth.exceptions.RefreshError("expired"),
            503,
        ),
        (
            "権限エラー (503)",
            {"message": "おすすめは？"},
            genai_errors.ClientError(
                403, {"error": {"code": 403, "message": "denied", "status": "PERMISSION_DENIED"}}
            ),
            503,
        ),
        (
            "Vertex AI サーバーエラー (502)",
            {"message": "おすすめは？"},
            genai_errors.ServerError(
                500, {"error": {"code": 500, "message": "internal", "status": "INTERNAL"}}
            ),
            502,
        ),
    ],
)
def test_chat_api_error_responses_within_limit(
    app_client, monkeypatch, label, payload, error_to_raise, expected_status
):
    if error_to_raise is not None:
        def raise_error(msg, hist):
            raise error_to_raise

        monkeypatch.setattr(routes, "run_agent", raise_error)

    resp, elapsed = _measure(lambda: app_client.post("/api/chat", json=payload))
    assert resp.status_code == expected_status
    assert "error" in resp.get_json()
    _assert_within_limit(f"POST /api/chat error: {label}", elapsed)
