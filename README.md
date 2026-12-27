# Smart IT Helpdesk

A web helpdesk for Musasa Ridge Distributors, a **fictional** company in Harare. All people, tickets and email addresses in this project are made up.

**Status:** in progress (Phase 0, setup). See [ROADMAP.md](ROADMAP.md) for the plan.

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
