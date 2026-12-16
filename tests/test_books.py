import sqlite3

import pytest

import books
from http_utils import FetchError, fetch_json


def test_fetch_store_and_display(api_url, tmp_path, capsys):
    db = tmp_path / "books.db"
    books.main(["--source", "mock", "--api-url", f"{api_url}/books", "--db", str(db)])
    out = capsys.readouterr().out

    rows = sqlite3.connect(db).execute("SELECT title, author, publication_year FROM books").fetchall()
    titles = [r[0] for r in rows]
    # 12 records: 1 duplicate and 1 without a title are dropped
    assert len(rows) == 10
    assert titles.count("Clean Code") == 1
    assert "" not in titles
    assert "Fetched 11 books, 10 new" in out


def test_running_twice_adds_nothing(api_url, tmp_path):
    # Includes a book whose year is NULL, which a plain UNIQUE constraint misses.
    db = tmp_path / "books.db"
    args = ["--source", "mock", "--api-url", f"{api_url}/books", "--db", str(db)]
    books.main(args)
    books.main(args)
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM books").fetchone()[0] == 10


def test_sql_injection_title_is_stored_as_text(api_url, tmp_path):
    db = tmp_path / "books.db"
    books.main(["--source", "mock", "--api-url", f"{api_url}/books", "--db", str(db)])
    conn = sqlite3.connect(db)
    # The table still exists and the hostile title is just data
    found = conn.execute("SELECT 1 FROM books WHERE title LIKE 'Robert%DROP TABLE%'").fetchone()
    assert found is not None


def test_year_cleaning():
    parsed = books.parse_simple([
        {"title": "A", "author": "X", "publication_year": "1983"},
        {"title": "B", "author": "X", "publication_year": "unknown"},
        {"title": "C", "author": "X", "publication_year": True},
        {"title": "D", "author": None, "publication_year": 99999},
    ])
    assert [b.publication_year for b in parsed] == [1983, None, None, None]
    assert parsed[3].author == "Unknown"


def test_open_library_shape():
    payload = {"docs": [
        {"title": "Clean Code", "author_name": ["Robert C. Martin"], "first_publish_year": 2008},
        {"title": "Two Authors", "author_name": ["A", "B"]},
        {"author_name": ["No Title"]},
        "garbage",
    ]}
    parsed = books.parse_open_library(payload)
    assert [(b.title, b.author, b.publication_year) for b in parsed] == [
        ("Clean Code", "Robert C. Martin", 2008),
        ("Two Authors", "A, B", None),
    ]


def test_bad_url_and_404(api_url):
    with pytest.raises(FetchError):
        fetch_json("file:///etc/passwd")
    with pytest.raises(FetchError, match="404"):
        fetch_json(f"{api_url}/nope")
