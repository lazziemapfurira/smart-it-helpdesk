# Smart IT Helpdesk

A web helpdesk for Musasa Ridge Distributors, a **fictional** company in Harare. All people, tickets and email addresses in this project are made up.

**Status:** in progress (Phase 2, routing, deadlines and alerts). See [ROADMAP.md](ROADMAP.md) for the plan.

## Built with

Python, FastAPI, Jinja2, PostgreSQL and psycopg 3.

## Setup on Windows

You need Python 3.12 or later and PostgreSQL. In PowerShell, from this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Create the app's database account and its two databases. This asks for your `postgres` password, then for a new app password:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -d postgres -f scripts\create_databases.sql
```

Then open `.env` and put the app password on the `DB_PASSWORD` line. Never commit that file.

Create the tables. Run this again whenever a new file appears in `sql/`; files already applied are skipped:

```powershell
.\.venv\Scripts\python.exe -m scripts.apply_sql
```

Add the fictional teams, categories, routing rules, targets, holidays and staff. This is also safe to run again:

```powershell
.\.venv\Scripts\python.exe -m scripts.add_starter_data
```

Choose a `DEMO_PASSWORD` in `.env`, then give it to all the fictional staff:

```powershell
.\.venv\Scripts\python.exe -m scripts.set_demo_passwords
```

## Run the app

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The page says whether the database is connected. Press Ctrl+C in the terminal to stop the app.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests use `helpdesk_test` only, and refuse to run against any database whose name does not end in `_test`.

New to the terminal? [docs/commands.md](docs/commands.md) explains every everyday command, including how to stop the app.
