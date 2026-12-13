"""
商品検索ロジック（ミッション2で実装する穴埋めファイル）

AIエージェントが呼び出す「道具（ツール）」である search_gifts 関数を定義する。
"""
import json

from .db import get_connection, init_db

init_db()


def _load_products():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "category": row["category"],
            "price": row["price"],
            "stock": row["stock"],
            "individually_wrapped": bool(row["individually_wrapped"]),
            "allergens": json.loads(row["allergens"]),
            "description": row["description"],
        }
        for row in rows
    ]


# Gemini に渡すツール定義（Function Calling 用スキーマ）。
# ステップ2-2（ミッション2）で、この定義を app/agent.py の TOOLS リストに登録してください。
SEARCH_GIFTS_TOOL_SCHEMA = {
    "name": "search_gifts",
    "description": (
        "条件に合うお土産商品を検索する。"
        "利用者が指定したアレルギー品目・予算上限・カテゴリ・個包装の希望などに基づいて、"
        "おすすめできる商品のリストを返す。"
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "allergens": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "description": "利用者が申告したアレルギー品目（例: [\"卵\", \"乳\"]）。指定がなければ空配列。",
            },
            "budget": {
                "type": "INTEGER",
                "description": "予算の上限金額（円）。指定がなければ指定しない。",
            },
            "category": {
                "type": "STRING",
                "description": "希望カテゴリ（例: \"和菓子\" \"洋菓子\" \"おつまみ・特産品\"）。指定がなければ指定しない。",
            },
            "individually_wrapped": {
                "type": "BOOLEAN",
                "description": "個包装の商品に絞りたい場合は true。",
            },
            "limit": {
                "type": "INTEGER",
                "description": "返却する最大件数。",
            },
        },
        "required": [],
    },
}


def search_gifts(allergens=None, budget=None, category=None,
                  individually_wrapped=None, limit=3):
    """
    条件に合うお土産商品を検索して返す。
    """
    products = _load_products()
    candidates = products


    return candidates[:limit]
