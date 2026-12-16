# AccuKnox: AI Security Engineer Trainee Assignment

**Abhisek Thakur** · [GitHub](https://github.com/ABHISEK45)

| Assignment | Where |
|---|---|
| Problem Statement 1: three Python tasks | [`problem1/`](problem1) (this page explains them) |
| Problem Statement 1: links to my most complex Python and database code | [below](#links-to-my-most-complex-code) |
| Assignment 2: self-rating, LLM chatbot architecture, vector databases | [`answers/assignment2.md`](answers/assignment2.md) |
| Assignment 3: project I'm proud of | [`answers/assignment3.md`](answers/assignment3.md) |

---

## Problem Statement 1

Three small command-line scripts in Python 3.10+, using SQLite (built into Python), `requests` and `matplotlib`.

```
problem1/
├── books.py          # Task 1: API -> SQLite -> display
├── scores.py         # Task 2: API -> average -> bar chart
├── csv_import.py     # Task 3: CSV -> SQLite
├── http_utils.py     # shared, hardened JSON fetcher
├── mock_api.py       # local REST API so everything runs offline
└── data/             # sample books, students and users (with some bad records on purpose)
tests/                # 13 pytest tests, including the bad-data cases
docs/                 # sample output and the generated chart
```

### Setup

```bash
git clone https://github.com/ABHISEK45/accuknox-ai-security-assignment
cd accuknox-ai-security-assignment
python3 -m venv .venv && source .venv/bin/activate     # Windows: py -m venv .venv, then .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                                     # 13 passed
```

On macOS and Linux the command outside the virtual environment is `python3`; once `.venv` is active, `python` works.

Start the local mock API in a second terminal (needed for Task 2, optional for Task 1):

```bash
python problem1/mock_api.py          # http://127.0.0.1:8000/books and /students
```

### Task 1: API data retrieval and storage

```bash
# Real public API (Open Library)
python problem1/books.py --query "clean code" --limit 10

# Or the local mock API
python problem1/books.py --source mock --api-url http://127.0.0.1:8000/books
```

1. Fetches books from the API (Open Library's `search.json`, or the mock `/books`).
2. Validates and cleans each record: title is required, author defaults to "Unknown", year must be a sensible number.
3. Saves them to `books.db` (table `books`) in one transaction, skipping duplicates.
4. Prints every stored book as a table.

Sample output from the mock API ([full output](docs/books_output.txt)):

```text
Fetched 11 books, 10 new, 10 in books.db

ID  Title                                     Author                          Year
--  ----------------------------------------  ------------------------------  ----
6   Operating System Concepts                 Abraham Silberschatz            1983
5   Introduction to Algorithms                Thomas H. Cormen                1990
...
11  Robert'); DROP TABLE books;--             Bobby Tables                    2007
...
10  Book With A Bad Year                      Test Author                     -
```

The SQL-injection title is stored as plain text and the table is still there, because every query is parameterised.

### Task 2: data processing and visualisation

```bash
python problem1/scores.py --api-url http://127.0.0.1:8000/students --out scores_chart.png
```

```text
Students: 10
Average score: 76.2
Median score:  77.0
Highest: Vihaan (95)
Lowest:  Rohan (54)

Skipped 3 invalid record(s):
  - Ghost: missing score
  - Overflow: score 140 is outside 0-100
  - record 12: missing name
```

![Bar chart of student scores with the average line](docs/scores_chart.png)

### Task 3: CSV data import to a database

```bash
python problem1/csv_import.py problem1/data/users.csv --db users.db
```

```text
Inserted: 6
Skipped duplicates: 1
Invalid rows: 3
  - line 8: name is empty
  - line 9: invalid email 'not-an-email'
  - line 10: name looks like a spreadsheet formula
Users in users.db: 6
```

### Assumptions

The task said to make and document assumptions, so here they are.

**General**
- Python 3.10+ and SQLite are enough; no server database is needed for this size of data.
- Each script is a command-line tool with options, so it can be reused with a different API URL, database file or CSV.
- Data from an API or a CSV file is **untrusted input**. It is validated before use, and invalid records are skipped and reported instead of crashing the whole run.

**Task 1 (books)**
- No specific API was given, so I used the public **Open Library Search API** (`https://openlibrary.org/search.json`), which returns `title`, `author_name` (a list) and `first_publish_year`. Multiple authors are joined with commas.
- Because a public API may be down, rate-limited or blocked on some networks, I also included a **local mock API** with the format `[{"title", "author", "publication_year"}]`. The tests use it, so they never depend on the internet.
- A book is a duplicate if title, author and year all match. A unique index on `(title, author, COALESCE(publication_year, -1))` enforces this, because a plain `UNIQUE` constraint lets rows with a NULL year be inserted again (SQLite treats every NULL as different). One of the tests caught exactly this.
- A missing or invalid year is stored as NULL rather than guessed.
- "Display" means printing a table in the terminal.

**Task 2 (scores)**
- No API was given, so the mock API serves `/students` as `[{"id", "name", "score"}]`, one score per student, out of 100.
- Scores must be numbers from 0 to 100. Missing, non-numeric, out-of-range or NaN scores are excluded from the average and listed as skipped. Numeric strings like `"80"` are accepted.
- "Average" is the mean of valid scores. I also report the median, highest and lowest.
- The chart is saved as a PNG (so it works on servers with no display), sorted by score, coloured by above or below average, with the average as a dashed line.

**Task 3 (CSV)**
- The CSV has a header row with at least `name` and `email`. Header names are matched without regard to case or spaces, and an Excel BOM is handled.
- Email is the unique key, compared case-insensitively and stored in lower case. Re-running the import adds nothing new.
- Email validation is a practical check (one `@`, no spaces, a dot in the domain), not full RFC 5322.
- Names starting with `=`, `+`, `-` or `@` are rejected, so the table is safe to export back to Excel (CSV formula injection).
- The whole file is imported in one transaction.

### Security choices

Since the role is AI security, I wrote these scripts the way I'd want untrusted data handled:

| Risk | What the code does |
|---|---|
| SQL injection | Only parameterised queries (`?` placeholders); a hostile title is in the sample data and a test checks it |
| Hanging or huge API responses | 10 s timeout, 5 MB response cap, JSON content-type check |
| Non-HTTP URLs (`file://`) | Rejected before any request is made |
| Flaky network | 3 attempts with backoff for network and 5xx errors; 4xx errors fail fast |
| Bad or malicious records | Type and range checks, length limits, invalid rows reported, not inserted |
| CSV formula injection | Names starting with formula characters are rejected |
| Duplicates and re-runs | Unique constraints plus `INSERT OR IGNORE`, so every script can be re-run safely |

---

## Links to my most complex code

### Most complex Python code: [review-insights-ai](https://github.com/ABHISEK45/review-insights-ai)

An Apify Actor that turns hundreds of Google Maps, Trustpilot, app store or Amazon reviews into one report per business: rating trends, top complaints and praises with real quotes, urgent issues (safety, fraud, hygiene) and draft replies to negative reviews.

- Normalises the different output formats of several review scrapers into one model ([`src/normalize.py`](https://github.com/ABHISEK45/review-insights-ai/blob/main/src/normalize.py)).
- All statistics are calculated in code, not by the LLM ([`src/stats.py`](https://github.com/ABHISEK45/review-insights-ai/blob/main/src/stats.py)).
- The LLM's JSON answer is validated with Pydantic, and every quote and review ID it returns is checked against the real reviews before it reaches the report, so hallucinated quotes are dropped ([`src/analyzer.py`](https://github.com/ABHISEK45/review-insights-ai/blob/main/src/analyzer.py)).
- Handles API quota errors with retries and a fallback model, and has unit tests for each module.

### Most complex database code: [RowGuard](https://github.com/ABHISEK45/RowGuard)

Data-quality tests for tables: rules are written in YAML, and RowGuard compiles each rule into one SQL `SELECT` that returns the rows breaking it, then runs it and reports pass or fail with those rows. Works as a CLI and as a GitHub Action.

- SQL compiler for unique, not-empty, foreign-key-exists, range and custom-SQL rules, with identifier quoting per SQL dialect and all values passed as parameters ([`src/core/build-sql.ts`](https://github.com/ABHISEK45/RowGuard/blob/main/src/core/build-sql.ts)).
- Adapters for SQLite and for Grist documents, including Grist's own "blank" values besides NULL ([`src/adapters/`](https://github.com/ABHISEK45/RowGuard/tree/main/src/adapters)).
- A demo shop database with deliberate problems shows it in action ([`demo/`](https://github.com/ABHISEK45/RowGuard/tree/main/demo)).

It is written in TypeScript. For database code in Python, see this assignment's [`problem1/books.py`](problem1/books.py) and [`problem1/csv_import.py`](problem1/csv_import.py), and the SQLAlchemy models in my [fact-check-agent](https://github.com/ABHISEK45/fact-check-agent).
