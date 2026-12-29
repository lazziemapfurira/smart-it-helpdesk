# Smart IT Helpdesk

A web helpdesk for Musasa Ridge Distributors, a **fictional** company in Harare. All people, tickets and email addresses in this project are made up.

**Status:** in progress. Phases 0 to 3 are built, and Phase 4 (AI with human approval) is next. See [ROADMAP.md](ROADMAP.md) for the plan.

## Built with

Python, FastAPI, Jinja2, PostgreSQL and psycopg 3.

## Dashboard

A three-page Power BI report on 2,000 generated tickets, from December 2025 to November 2026. **The company and all of its data are fictional.** Some patterns were built into the data on purpose, so these findings show how the dashboard works, not results from a real business.

**Overview: are we keeping up?** The backlog stayed steady, but only 78.9% of tickets met their resolution target.

![Overview page: ticket volume, open backlog and targets met](docs/screenshots/dashboard-overview.png)

**Teams: which team needs help?**

![Teams page: workload, targets met and missed deadlines by team](docs/screenshots/dashboard-teams.png)

**Problems: what should we fix first?**

![Problems page: top categories, repeat issues and busiest times](docs/screenshots/dashboard-problems.png)

The three findings:

1. **Applications needs more capacity:** it received 32% of tickets but had 65% of missed deadlines.
2. **The warehouse label printer needs fixing:** the same paper jam was logged 54 times in a year.
3. **Monday mornings need cover:** Mondays average 11.7 tickets, against 6.2 to 7.5 on other working days.

[Read the full findings](docs/dashboard-findings.md), with recommended actions and what the data does not prove.

To explore the report, open the [Power BI file](powerbi/helpdesk.pbix) in Power BI Desktop, or view the [PDF version](powerbi/helpdesk.pdf). The data is saved inside the Power BI file, so it opens without the database, but **Refresh** only works if you have set up the demo database yourself.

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
