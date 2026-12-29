# Smart IT Helpdesk

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power_BI-dashboard-B5522B)

**An IT helpdesk that sends each request to the right team, sets a deadline in working hours and emails an alert before it is missed. A Power BI report then shows where the teams are struggling.**

[![Overview page of the Power BI report](docs/screenshots/dashboard-overview.png)](docs/dashboard-findings.md)

[Findings](docs/dashboard-findings.md) · [Report as PDF](powerbi/helpdesk.pdf) · [Power BI file](powerbi/helpdesk.pbix) · [Setup](#setup-on-windows) · [Roadmap](ROADMAP.md)

> **The company and all of its data are fictional.** Musasa Ridge Distributors, its staff and its tickets were made up for this project.

## What it does

| | |
|---|---|
| **Sets the priority** | From how many people are affected and how badly work is blocked. Nobody picks "urgent" for themselves. |
| **Finds the team** | Routing rules are rows in a database table, so they can change without new code. |
| **Counts working hours** | Deadlines skip nights, weekends and public holidays, and pause while waiting on the user. |
| **Sends alerts** | For each deadline, one email when it is close and one if it is missed. The same alert never goes out twice. |
| **Keeps a full history** | Every change is recorded with who, when, and the old and new values. |
| **Protects tickets** | Requesters see only their own tickets, checked on the server for every page. |

For example, a P2 ticket logged on Friday at 16:30 has 9 working hours to be resolved. It uses 30 minutes on Friday and is due on Monday at 16:30.

## The app

**The ticket queue** shows technicians the most urgent work first, with the next deadline for each ticket.

![Ticket queue: eight open tickets with priority, team, status and next deadline](docs/screenshots/app-queue.png)

| Logging a request | Working on a ticket |
|---|---|
| ![Request form asking what is wrong, who is affected and how badly work is blocked](docs/screenshots/app-request.png) | ![Ticket page with deadlines, replies and an internal note hidden from the requester](docs/screenshots/app-ticket.png) |

The tickets in these pictures were made up to show how the pages look.

## How it works

```mermaid
flowchart LR
    A["Staff member"] -->|logs a request| B["FastAPI web app"]
    T["Technician"] -->|assigns, replies, resolves| B
    B <--> D[("PostgreSQL")]
    S["Check every 15 minutes"] --> D
    S -->|due soon or overdue| E["Email alert"]
    G["Ticket generator"] -->|2,000 fictional tickets| R[("Demo database")]
    R -->|read-only SQL views| P["Power BI report"]
```

The report reads a separate demo database, so generated tickets never mix with the app's own. Its account is read-only and cannot see emails or password hashes.

## What the dashboard shows

The report covers 2,000 generated tickets from December 2025 to November 2026. Some patterns were built in on purpose, so these findings show how the dashboard works, not results from a real business.

| Finding | Evidence | Recommended action |
|---|---|---|
| **Applications needs more capacity** | 32% of tickets, but 65% of missed deadlines | Move simple requests to Service Desk and train a second person |
| **The warehouse label printer needs fixing** | The same paper jam, logged 54 times in a year | Service the printer instead of clearing each jam |
| **Monday mornings need cover** | 11.7 tickets on a Monday, against 6.2 to 7.5 on other working days | Keep Monday mornings free of meetings and planned work |

[Read the full findings](docs/dashboard-findings.md), including what the data does not prove.

| Teams: which team needs help? | Problems: what should we fix first? |
|---|---|
| ![Teams page: workload, targets met and missed deadlines by team](docs/screenshots/dashboard-teams.png) | ![Problems page: top categories, repeat issues and busiest times](docs/screenshots/dashboard-problems.png) |

The data is saved inside the Power BI file, so it opens without the database. **Refresh** only works if you have set up the demo database yourself.

## How it was checked

- **305 automated tests** cover the business rules, permissions, deadlines and reporting views.
- **The dashboard figures match SQL** run directly on the database, including every cell of the busiest-times heat map.
- **Tests cannot do harm:** they use their own database and never send a real email.

## Project status

| Phase | Status |
|---|---|
| Core tickets, login and permissions | Built |
| Routing, deadlines and email alerts | Built |
| Generated data and Power BI report | Built |
| AI suggestions that a person must approve | Next |

**Current limits:** it runs on one computer, has no real users, and sends alerts only while that computer is on.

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
