"""Build data/products.db from the EWG product JSONL.

    uv run python scripts/build_products_db.py data/raw/ewg_product_structured.jsonl
    uv run python scripts/build_products_db.py gs://ac215-skincare/EWG_face_product/ewg_product_structured.jsonl

Optional --prices CSV (columns: title,brand,price_usd,size) adds a price snapshot
used by find_dupes. Rows are matched on lowercased title + brand.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skinme.config import DATA_DIR  # noqa: E402
from skinme.stores.products import SCHEMA  # noqa: E402


def read_lines(src: str):
    if src.startswith("gs://"):
        from google.cloud import storage

        bucket, _, name = src[5:].partition("/")
        text = storage.Client().bucket(bucket).blob(name).download_as_text()
        yield from text.splitlines()
    else:
        with open(src, encoding="utf-8") as f:
            yield from f


def _structured(value, default):
    """Fields arrive as objects, JSON strings, or Python-literal strings (the full EWG export)."""
    if not isinstance(value, str):
        return value or default
    if not value.strip():
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return default


def to_row(p: dict) -> tuple | None:
    labels = _structured(p.get("label_sections"), {})
    ingredients = ((labels.get("ingredients") or {}).get("text") or "").strip()
    title = (p.get("title") or "").strip()
    if not title or not ingredients:
        return None
    links = _structured(p.get("buy_button_urls"), [])
    return (
        title,
        (p.get("brand") or "").strip(),
        (p.get("category") or "").strip(),
        ingredients,
        ((labels.get("directions") or {}).get("text") or "").strip(),
        json.dumps(links[:3]),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="JSONL path or gs:// URI")
    ap.add_argument("--out", default=str(DATA_DIR / "products.db"))
    ap.add_argument("--prices", help="optional CSV: title,brand,price_usd,size")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)

    seen, rows, bad = set(), [], 0
    for line in read_lines(args.source):
        line = line.strip()
        if not line:
            continue
        try:
            row = to_row(json.loads(line))
        except (json.JSONDecodeError, AttributeError, TypeError):
            bad += 1
            continue
        if row is None:
            continue
        key = (row[0].lower(), row[1].lower())
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)

    db.executemany(
        "INSERT INTO products (title, brand, category, ingredients, directions, buy_links) VALUES (?,?,?,?,?,?)", rows
    )

    priced = 0
    if args.prices:
        with open(args.prices, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cur = db.execute(
                    "UPDATE products SET price = ?, size = ? WHERE lower(title) = ? AND lower(brand) = ?",
                    (float(r["price_usd"]), r.get("size") or None, r["title"].lower(), r["brand"].lower()),
                )
                priced += cur.rowcount

    db.execute("INSERT INTO products_fts(products_fts) VALUES ('rebuild')")
    db.commit()
    db.execute("VACUUM")
    db.close()
    tmp.replace(out)
    print(f"wrote {out}: {len(rows)} products ({bad} unreadable lines skipped, {priced} priced)")


if __name__ == "__main__":
    main()
