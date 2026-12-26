"""ProductStore: fetch candidate products. Ranking and exclusion live in ingredients.py.

local      -> SqliteProductStore (data/products.db, built by scripts/build_products_db.py)
production -> PostgresProductStore (Cloud SQL), milestone 7
"""

from __future__ import annotations

import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from skinme.config import get_settings
from skinme.stores.ingredients import Product, expand

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    brand TEXT,
    category TEXT,
    ingredients TEXT,
    directions TEXT,
    buy_links TEXT,          -- JSON list
    price REAL,              -- USD, from the price snapshot when known
    size TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
    title, brand, ingredients, content='products', content_rowid='id'
);
"""


class ProductStore(Protocol):
    def candidates(self, ingredients: list[str], category: str | None = None, limit: int = 300) -> list[Product]:
        """Products whose label contains any spelling of any of `ingredients`."""

    def find_by_name(self, query: str, limit: int = 5) -> list[Product]:
        """Products whose title or brand matches the words in `query`."""

    def get(self, product_id: int) -> Product | None: ...

    def count(self) -> int: ...


_NAME_STOPWORDS = {"by", "the", "a", "an", "from", "dupe", "dupes", "for", "of", "and", "with"}


def _phrase(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


class SqliteProductStore:
    def __init__(self, path: Path):
        if not Path(path).exists():
            raise FileNotFoundError(f"{path} not found: run scripts/build_products_db.py first")
        self._db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self._db.row_factory = sqlite3.Row

    @staticmethod
    def _row(r: sqlite3.Row) -> Product:
        return Product(
            id=r["id"],
            title=r["title"],
            brand=r["brand"] or "",
            category=r["category"] or "",
            ingredients=r["ingredients"] or "",
            directions=r["directions"] or "",
            buy_links=json.loads(r["buy_links"] or "[]"),
            price=r["price"],
            size=r["size"],
        )

    def candidates(self, ingredients: list[str], category: str | None = None, limit: int = 300) -> list[Product]:
        spellings = sorted({s for ing in ingredients for s in expand(ing)})
        if not spellings:
            return []
        match = "ingredients : (" + " OR ".join(_phrase(s) for s in spellings) + ")"
        sql = "SELECT p.* FROM products_fts f JOIN products p ON p.id = f.rowid WHERE products_fts MATCH ?"
        args: list = [match]
        if category:
            sql += " AND lower(p.category) LIKE ?"
            args.append(f"%{category.lower()}%")
        sql += " LIMIT ?"
        args.append(limit)
        return [self._row(r) for r in self._db.execute(sql, args)]

    def find_by_name(self, query: str, limit: int = 5) -> list[Product]:
        words = [w for w in re.findall(r"[\w&'-]+", query.lower()) if w not in _NAME_STOPWORDS]
        if not words:
            return []
        sql = (
            "SELECT p.* FROM products_fts f JOIN products p ON p.id = f.rowid "
            "WHERE products_fts MATCH ? ORDER BY bm25(products_fts) LIMIT ?"
        )
        rows = self._db.execute(sql, ("{title brand} : (" + " AND ".join(_phrase(w) for w in words) + ")", limit))
        hits = [self._row(r) for r in rows]
        if hits or len(words) < 2:
            return hits
        # Names come back from the model reworded ("X by Brand", extra words): rank by any word,
        # keep hits that contain most of the query words.
        rows = self._db.execute(sql, ("{title brand} : (" + " OR ".join(_phrase(w) for w in words) + ")", 50))
        need = max(2, round(len(words) * 0.6))
        out = []
        for r in rows:
            p = self._row(r)
            text = f"{p.title} {p.brand}".lower()
            if sum(w in text for w in words) >= need:
                out.append(p)
        return out[:limit]

    def get(self, product_id: int) -> Product | None:
        r = self._db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return self._row(r) if r else None

    def count(self) -> int:
        return self._db.execute("SELECT count(*) FROM products").fetchone()[0]


class PostgresProductStore:
    """Cloud SQL backend for SKINME_ENV=production (milestone 7). Same contract as SqliteProductStore."""

    def __init__(self, dsn: str):
        raise NotImplementedError("PostgresProductStore is milestone 7; use PRODUCT_BACKEND=sqlite for now")


@lru_cache(maxsize=1)
def get_product_store() -> ProductStore:
    s = get_settings()
    if s.product_backend == "sqlite":
        return SqliteProductStore(s.products_db)
    if s.product_backend == "postgres":
        import os

        return PostgresProductStore(os.environ.get("DATABASE_URL", ""))
    raise ValueError(f"unknown PRODUCT_BACKEND {s.product_backend!r}")
