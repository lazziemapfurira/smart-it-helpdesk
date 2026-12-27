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

Then open `.env` and replace the placeholders. Never commit that file.
