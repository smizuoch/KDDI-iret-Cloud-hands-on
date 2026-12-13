"""
SQLiteデータベースの接続・初期化。

商品データは app/data/products.db というSQLiteファイル1つに保存される。
ファイルが存在しない場合は、起動時に自動でテーブルを作成し、
products_seed.json の内容を初期データとして投入する。
"""
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "products.db"
SEED_PATH = Path(__file__).parent / "data" / "products_seed.json"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    is_new_db = not DB_PATH.exists()

    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL,
            individually_wrapped INTEGER NOT NULL,
            allergens TEXT NOT NULL,
            description TEXT NOT NULL
        )
        """
    )

    if is_new_db:
        with open(SEED_PATH, encoding="utf-8") as f:
            products = json.load(f)

        conn.executemany(
            """
            INSERT INTO products
                (id, name, category, price, stock, individually_wrapped, allergens, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["id"],
                    p["name"],
                    p["category"],
                    p["price"],
                    p["stock"],
                    int(p["individually_wrapped"]),
                    json.dumps(p["allergens"], ensure_ascii=False),
                    p["description"],
                )
                for p in products
            ],
        )
        conn.commit()

    conn.close()
