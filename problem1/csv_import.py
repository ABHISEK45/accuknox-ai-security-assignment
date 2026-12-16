"""Task 3: read users (name, email) from a CSV file and insert them into SQLite.

Example:
    python problem1/csv_import.py problem1/data/users.csv --db users.db
"""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

# Practical email check (not full RFC 5322): one @, no spaces, a dot in the domain.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
MAX_NAME = 100
MAX_EMAIL = 254  # the longest valid email address
# Characters that make spreadsheets treat a cell as a formula (CSV injection).
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


@dataclass
class ImportResult:
    inserted: int = 0
    duplicates: int = 0
    invalid: list[str] = field(default_factory=list)


def validate_row(line_no: int, row: dict) -> tuple[str, str] | str:
    """Return (name, email) for a good row, or an error message."""
    name = " ".join((row.get("name") or "").split())
    email = (row.get("email") or "").strip().lower()
    if not name:
        return f"line {line_no}: name is empty"
    if len(name) > MAX_NAME:
        return f"line {line_no}: name longer than {MAX_NAME} characters"
    if name.startswith(FORMULA_PREFIXES):
        return f"line {line_no}: name looks like a spreadsheet formula"
    if len(email) > MAX_EMAIL or not EMAIL_RE.match(email):
        return f"line {line_no}: invalid email {email!r}"
    return name, email


def import_csv(csv_path: Path, conn: sqlite3.Connection) -> ImportResult:
    result = ImportResult()
    conn.executescript(SCHEMA)

    # utf-8-sig also strips the BOM that Excel adds
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = {h.strip().lower() for h in (reader.fieldnames or [])}
        if not {"name", "email"} <= headers:
            raise ValueError(f"CSV must have 'name' and 'email' columns, found: {sorted(headers)}")

        with conn:  # whole file in one transaction
            for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
                row = {(k or "").strip().lower(): v for k, v in raw.items()}
                checked = validate_row(line_no, row)
                if isinstance(checked, str):
                    result.invalid.append(checked)
                    continue
                cur = conn.execute(
                    "INSERT OR IGNORE INTO users (name, email) VALUES (?, ?)",  # parameterised
                    checked,
                )
                if cur.rowcount == 1:
                    result.inserted += 1
                else:
                    result.duplicates += 1
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import users from a CSV file into SQLite.")
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--db", type=Path, default=Path("users.db"))
    args = parser.parse_args(argv)

    with sqlite3.connect(args.db) as conn:
        result = import_csv(args.csv_file, conn)
        total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    print(f"Inserted: {result.inserted}")
    print(f"Skipped duplicates: {result.duplicates}")
    print(f"Invalid rows: {len(result.invalid)}")
    for msg in result.invalid:
        print(f"  - {msg}")
    print(f"Users in {args.db}: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
