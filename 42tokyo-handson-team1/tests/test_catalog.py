"""商品一覧の受け入れテスト。モデル、ネットワーク、ログインは不要。"""
from itertools import product
import json
from pathlib import Path
import re

import pytest

from app import create_app, routes, tools

SEED = json.loads((Path(__file__).resolve().parents[1] / "app/data/products_seed.json").read_text())
AVAILABLE = {row["id"] for row in SEED if row["stock"] > 0}


@pytest.fixture
def client(monkeypatch):
    for key in ("BASIC_AUTH_USER", "BASIC_AUTH_PASSWORD", "K_SERVICE"):
        monkeypatch.delenv(key, raising=False)
    return create_app().test_client()


def rendered(client, **params):
    response = client.get("/", query_string=params)
    assert response.status_code == 200
    return re.findall(r'data-id="([^"]+)"', response.get_data(as_text=True))


def test_initial_page_and_paging(client):
    assert rendered(client) == ["wagashi001", "wagashi002", "wagashi003"]
    ids = [item for page in range(1, 6) for item in rendered(client, page=page)]
    assert len(ids) == len(set(ids)) == 13
    assert set(ids) == AVAILABLE
    assert "wagashi004" not in ids and "otsumami003" not in ids
    assert rendered(client, limit=100) == ids
    assert rendered(client, limit=4, page=4) == ["otsumami005"]


@pytest.mark.parametrize("params, expected", [
    (dict(category="和菓子", wrap="yes", budget=800), ["wagashi003"]),
    (dict(category="和菓子", wrap="yes", budget=799), []),
    (dict(category="洋菓子", wrap="yes", budget=800), ["yougashi005"]),
    (dict(category="洋菓子", wrap="yes", budget=1500, allergen="卵"), ["yougashi005"]),
    (dict(category="洋菓子", wrap="yes", budget=1500, allergen=["卵", "乳"]), []),
    (dict(category="おつまみ・特産品", wrap="yes", budget=900, allergen="落花生"), ["otsumami001"]),
    (dict(wrap="no"), ["wagashi005", "otsumami002", "otsumami005"]),
    (dict(budget=699), []),
    (dict(budget=0), []),
    (dict(category="洋菓子", page=2), ["yougashi004", "yougashi005"]),
])
def test_matching_product_ids(client, params, expected):
    assert rendered(client, **params) == expected
    assert rendered(client, fragment="results", **params) == expected


def test_actual_product_information(client):
    text = client.get("/", query_string=dict(category="和菓子", wrap="yes", budget=800)).get_data(as_text=True)
    assert "こしあん最中" in text and "¥ 800" in text and "未登録" in text
    assert "カステラ饅頭" not in text and "黒糖ふ菓子" not in text
    assert 'type="text"' not in text and 'type="number"' not in text
    assert "条件に合う商品がありません" in client.get("/?budget=1").get_data(as_text=True)


@pytest.mark.parametrize("egg", ["卵", "たまご", "玉子", "タマゴ", " 卵 ", "ﾀﾏｺﾞ"])
def test_egg_and_unknown_information(client, egg):
    # 未登録の商品2点は、アレルゲン指定時には候補から外す。
    assert rendered(client, allergen=[egg, "卵"], limit=100) == [
        "wagashi005", "yougashi005", "otsumami001", "otsumami004", "otsumami005"
    ]


@pytest.mark.parametrize("params", [
    dict(limit=0), dict(limit=2), dict(limit=101), dict(limit="3.5"), dict(limit="abc"),
    dict(budget=-1), dict(budget="1.5"), dict(budget="abc"), dict(page=0),
    dict(wrap="invalid"), dict(category="未分類"), dict(allergen="未登録"),
])
def test_invalid_filters_do_not_show_unfiltered_items(client, params):
    response = client.get("/", query_string=params)
    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert "data-id=" not in html
    assert 'href="/">商品一覧に戻る</a>' in html
    assert "絞り込み条件を確認してください" in html


def test_bad_request_does_not_link_to_external_referrer(client):
    response = client.get("/?limit=101", headers={"Referer": "https://example.org/"})
    assert response.status_code == 400
    assert b"example.org" not in response.data


def test_invalid_chat_message_still_returns_json(client):
    response = client.post("/api/chat", json={"message": " "})
    assert response.status_code == 400
    assert response.get_json() == {"error": "message is required"}


@pytest.mark.parametrize("params", [
    dict(limit=True), dict(limit=3.5), dict(limit=101), dict(limit=-1),
    dict(budget=True), dict(budget=1.5), dict(budget=-5), dict(category="不明"),
    dict(allergens="卵"), dict(allergens=[None]), dict(individually_wrapped=0),
])
def test_invalid_tool_input(params):
    with pytest.raises(ValueError):
        tools.search_gifts(**params)


def test_limit_after_filtering(client, monkeypatch):
    # 実商品15件では確認できない上限と、先に件数制限してしまうバグを検証。
    rows = [dict(SEED[0], id=f"sample-{i}", stock=1 if i >= 40 else 0)
            for i in range(150)]
    rows[0]["stock"], rows[1]["stock"] = -1, None
    monkeypatch.setattr(routes, "_load_products", lambda: rows)
    monkeypatch.setattr(tools, "_load_products", lambda: rows)
    for limit in (3, 4, 50, 99, 100):
        expected = [f"sample-{i}" for i in range(40, 40 + limit)]
        assert rendered(client, limit=limit) == expected
        assert [r["id"] for r in tools.search_gifts(limit=limit)] == expected
    assert rendered(client, limit=100, page=2) == [f"sample-{i}" for i in range(140, 150)]


# テスト側の期待値は固定した商品IDと価格から計算し、実装側の判定関数に依存しない。
EGG = {"wagashi001", "wagashi002", "yougashi001", "yougashi002", "yougashi003", "yougashi004"}
MILK = {"yougashi001", "yougashi002", "yougashi003", "yougashi004", "yougashi005"}
UNKNOWN = {"wagashi003", "otsumami002"}


@pytest.mark.parametrize("allergens, blocked", [
    ([], set()), (["卵"], EGG), (["たまご"], EGG), (["乳"], MILK),
    (["卵", "乳"], EGG | MILK), (["落花生"], {"otsumami004"}),
    (["アーモンド"], {"yougashi004"}), (["かに", "えび"], {"otsumami005"}),
])
def test_combined_search(monkeypatch, allergens, blocked):
    """47予算 × 4ジャンル × 3包装 × 8アレルゲン条件 × 5件数。"""
    rows = [dict(row) for row in SEED]
    monkeypatch.setattr(tools, "_load_products", lambda: rows)
    budgets = [None, 0] + [row["price"] + delta for row in SEED for delta in (-1, 0, 1)]
    categories = [None, "和菓子", "洋菓子", "おつまみ・特産品"]
    allowed = AVAILABLE - blocked - (UNKNOWN if allergens else set())
    for budget, category, wrapped in product(budgets, categories, [None, True, False]):
        expected = [
            row for row in SEED
            if row["id"] in allowed
            and (budget is None or row["price"] <= budget)
            and (category is None or row["category"] == category)
            and (wrapped is None or row["individually_wrapped"] is wrapped)
        ]
        for limit in (3, 4, 10, 99, 100):
            result = tools.search_gifts(allergens, budget, category, wrapped, limit)
            assert result == expected[:limit], (budget, category, wrapped, allergens, limit)
    assert rows == SEED
