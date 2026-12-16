import sqlite3
from pathlib import Path

import pytest

import csv_import

SAMPLE = Path(__file__).resolve().parents[1] / "problem1" / "data" / "users.csv"


def test_sample_file(tmp_path):
    conn = sqlite3.connect(tmp_path / "users.db")
    result = csv_import.import_csv(SAMPLE, conn)

    assert result.inserted == 6
    assert result.duplicates == 1  # Meera's email appears twice in different case
    assert len(result.invalid) == 3  # empty name, bad email, formula in name
    names = {r[0] for r in conn.execute("SELECT name FROM users")}
    assert "Verma, Ishita" in names  # quoted comma handled by the csv module


def test_reimport_is_idempotent(tmp_path):
    conn = sqlite3.connect(tmp_path / "users.db")
    csv_import.import_csv(SAMPLE, conn)
    second = csv_import.import_csv(SAMPLE, conn)
    assert second.inserted == 0
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 6


def test_missing_columns(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("full_name,mail\nA,a@b.com\n")
    with pytest.raises(ValueError, match="name"):
        csv_import.import_csv(bad, sqlite3.connect(":memory:"))


def test_header_with_bom_and_spaces(tmp_path):
    f = tmp_path / "excel.csv"
    f.write_text("﻿ Name , Email \nAsha,asha@example.com\n", encoding="utf-8")
    result = csv_import.import_csv(f, sqlite3.connect(":memory:"))
    assert result.inserted == 1
