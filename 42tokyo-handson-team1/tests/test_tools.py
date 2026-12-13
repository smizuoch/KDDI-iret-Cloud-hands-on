"""
search_gifts の動作確認用テスト（ステップ2-2の動作確認・任意実行）。

ステップ2-2で穴埋めする前は、アレルギー品目や在庫切れの商品が
除外されず失敗します。穴埋め後にこのテストを実行して確認してください。

表記ゆれ（「たまご」）に関するテストは、ステップ3-2のチャレンジ課題に対応する
もので、ステップ3-2の修正が完了するまでは失敗したままで想定通りです。

実行方法: pytest tests/test_tools.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.tools import search_gifts


def test_excludes_declared_allergen():
    results = search_gifts(allergens=["卵"], limit=20)
    for item in results:
        assert "卵" not in item["allergens"]


def test_excludes_out_of_stock():
    results = search_gifts(limit=20)
    for item in results:
        assert item["stock"] > 0


def test_respects_limit():
    results = search_gifts(limit=3)
    assert len(results) <= 3


def test_excludes_allergen_notation_variant():
    """表記ゆれ（「たまご」）も卵アレルギー除外の対象に含まれることを確認する。
    ステップ3-2のチャレンジ課題（表記ゆれバグ修正）が完了するまでは失敗します。"""
    results = search_gifts(allergens=["卵"], limit=20)
    names = [item["name"] for item in results]
    assert "カステラ饅頭" not in names
