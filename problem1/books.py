"""Task 1: fetch books from a REST API, store them in SQLite, and display them.

Two sources are supported:
    --source openlibrary   the public Open Library search API (default)
    --source mock          the local mock API in mock_api.py (works offline)

Examples:
    python problem1/books.py --query "clean code" --limit 10
    python problem1/books.py --source mock --api-url http://127.0.0.1:8000/books
"""

from __future__ import annotations

import argparse
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Iterable

try:  # works both as "python problem1/books.py" and as an imported module
    from http_utils import fetch_json
except ImportError:  # pragma: no cover
    from problem1.http_utils import fetch_json

OPEN_LIBRARY_URL = "https://openlibrary.org/search.json"
DEFAULT_DB = Path("books.db")
MAX_TEXT = 300  # longest title/author we keep


@dataclass(frozen=True)
class Book:
    title: str
    author: str
    publication_year: int | None


SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT    NOT NULL,
    author           TEXT    NOT NULL,
    publication_year INTEGER CHECK (publication_year IS NULL OR publication_year BETWEEN 0 AND 3000),
    fetched_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);
-- A plain UNIQUE(title, author, publication_year) would not stop duplicates
-- when the year is NULL, because SQLite treats every NULL as different.
CREATE UNIQUE INDEX IF NOT EXISTS books_no_duplicates
    ON books (title, author, COALESCE(publication_year, -1));
"""


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())  # collapse whitespace and newlines
    return value[:MAX_TEXT] or None


def _clean_year(value: Any) -> int | None:
    # bool is a subclass of int, so rule it out explicitly
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if isinstance(value, int) and 0 < value <= date.today().year + 1:
        return value
    return None


def parse_open_library(payload: dict) -> list[Book]:
    """Open Library returns {"docs": [{"title", "author_name": [...], "first_publish_year"}]}."""
    books = []
    for doc in payload.get("docs", []):
        if not isinstance(doc, dict):
            continue
        authors = doc.get("author_name") or []
        author = ", ".join(a for a in authors if isinstance(a, str)) if isinstance(authors, list) else None
        book = _make_book(doc.get("title"), author, doc.get("first_publish_year"))
        if book:
            books.append(book)
    return books


def parse_simple(payload: Any) -> list[Book]:
    """The mock API returns [{"title", "author", "publication_year"}]."""
    if isinstance(payload, dict):  # also accept {"books": [...]}
        payload = payload.get("books", [])
    if not isinstance(payload, list):
        return []
    books = []
    for item in payload:
        if isinstance(item, dict):
            book = _make_book(item.get("title"), item.get("author"), item.get("publication_year"))
            if book:
                books.append(book)
    return books


def _make_book(title: Any, author: Any, year: Any) -> Book | None:
    title, author = _clean_text(title), _clean_text(author)
    if not title:
        return None  # a book without a title is not useful
    return Book(title=title, author=author or "Unknown", publication_year=_clean_year(year))


def fetch_books(source: str, api_url: str | None, query: str, limit: int) -> list[Book]:
    if source == "openlibrary":
        params = {"q": query, "limit": limit, "fields": "title,author_name,first_publish_year"}
        return parse_open_library(fetch_json(api_url or OPEN_LIBRARY_URL, params=params))
    return parse_simple(fetch_json(api_url or "http://127.0.0.1:8000/books"))[:limit]


def save_books(conn: sqlite3.Connection, books: Iterable[Book]) -> int:
    """Insert books; duplicates are skipped. Returns how many rows were new."""
    conn.executescript(SCHEMA)
    before = conn.total_changes
    with conn:  # one transaction: all rows or none
        conn.executemany(
            # Parameterised query: API data never becomes part of the SQL text.
            "INSERT OR IGNORE INTO books (title, author, publication_year) VALUES (?, ?, ?)",
            [(b.title, b.author, b.publication_year) for b in books],
        )
    return conn.total_changes - before


def load_books(conn: sqlite3.Connection) -> list[tuple]:
    return conn.execute(
        "SELECT id, title, author, publication_year FROM books ORDER BY publication_year IS NULL, publication_year, title"
    ).fetchall()


def format_table(rows: list[tuple]) -> str:
    headers = ("ID", "Title", "Author", "Year")
    cells = [tuple("-" if v is None else str(v) for v in row) for row in rows]
    cells = [(i, t[:50], a[:30], y) for i, t, a, y in cells]
    widths = [max([len(h)] + [len(r[col]) for r in cells]) for col, h in enumerate(headers)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths))
    out = [line, "  ".join("-" * w for w in widths)]
    out += ["  ".join(c.ljust(w) for c, w in zip(r, widths)) for r in cells]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch books from an API into SQLite and print them.")
    parser.add_argument("--source", choices=["openlibrary", "mock"], default="openlibrary")
    parser.add_argument("--api-url", help="Override the API URL")
    parser.add_argument("--query", default="python programming", help="Search text (Open Library only)")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args(argv)

    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")

    books = fetch_books(args.source, args.api_url, args.query, args.limit)
    with sqlite3.connect(args.db) as conn:
        added = save_books(conn, books)
        rows = load_books(conn)
    print(f"Fetched {len(books)} books, {added} new, {len(rows)} in {args.db}\n")
    print(format_table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
