"""
商品検索ロジック（ミッション2で実装する穴埋めファイル）

AIエージェントが呼び出す「道具（ツール）」である search_gifts 関数を定義する。
"""
import json
import unicodedata

from .db import get_connection, init_db

init_db()


def _load_products():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM products ORDER BY rowid").fetchall()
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


CATEGORIES = ("和菓子", "洋菓子", "おつまみ・特産品")
ALLERGENS = ("卵", "乳", "小麦", "大豆", "落花生", "アーモンド", "えび", "かに")
MIN_LIMIT, MAX_LIMIT = 3, 100


def _normalize_allergen(value):
    if not isinstance(value, str):
        raise ValueError("アレルゲンの指定が不正です")
    name = unicodedata.normalize("NFKC", value).strip()
    if name in ("たまご", "玉子", "タマゴ", "鶏卵"):
        return "卵"
    return name


def normalize_allergens(values):
    if values is None:
        return set()
    if not isinstance(values, (list, tuple)):
        raise ValueError("アレルゲンはリストで指定してください")
    names = {_normalize_allergen(value) for value in values}
    if not names.issubset(ALLERGENS):
        raise ValueError("未対応のアレルゲンです")
    return names


def in_stock(product):
    stock = product.get("stock")
    return type(stock) is int and stock > 0


def filter_products(products, *, allergens=None, budget=None, category=None,
                    individually_wrapped=None):
    """登録情報をもとに在庫のある商品を絞り込む。表示件数は絞り込み後に適用する。"""
    excluded = normalize_allergens(allergens)
    if budget is not None and (type(budget) is not int or budget < 0):
        raise ValueError("予算は0円以上の整数で指定してください")
    if category is not None and category not in CATEGORIES:
        raise ValueError("未対応のジャンルです")
    if individually_wrapped is not None and type(individually_wrapped) is not bool:
        raise ValueError("個包装の指定が不正です")

    matches = []
    for product in products:
        if not in_stock(product):
            continue
        if budget is not None and product["price"] > budget:
            continue
        if category and product["category"] != category:
            continue
        if individually_wrapped is not None and product["individually_wrapped"] != individually_wrapped:
            continue
        if excluded:
            # 空配列の確認範囲は不明なので、除外条件があるときは候補に含めない。
            labels = product.get("allergens")
            if not labels or any(_normalize_allergen(label) in excluded for label in labels):
                continue
        matches.append(product)
    return matches


def validate_limit(limit):
    if type(limit) is not int or not MIN_LIMIT <= limit <= MAX_LIMIT:
        raise ValueError(f"表示件数は{MIN_LIMIT}〜{MAX_LIMIT}件で指定してください")
    return limit


def search_gifts(allergens=None, budget=None, category=None,
                  individually_wrapped=None, limit=MIN_LIMIT):
    """在庫と指定条件を満たす商品を最大 limit 件返す。"""
    validate_limit(limit)
    return filter_products(
        _load_products(), allergens=allergens, budget=budget, category=category,
        individually_wrapped=individually_wrapped,
    )[:limit]
