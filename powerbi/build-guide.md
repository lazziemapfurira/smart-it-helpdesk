# Building the dashboard

Do these in order. [measures.md](measures.md) has the definitions and the DAX.

## 1. Connect

1. Open Power BI Desktop and start a blank report.
2. Choose **Get data > PostgreSQL database**.
3. Server: `localhost`. Database: `helpdesk_demo`. Mode: **Import**.
4. When asked to sign in, choose **Database** on the left. The user is `helpdesk_reader`, with the password you chose for it.
5. If it warns that the connection is not encrypted, choose **OK**. The database is on your own computer.
6. Tick `reporting.tickets`, `reporting.dates`, `reporting.teams`, `reporting.daily_backlog` and `reporting.snapshot`, then **Load**. Leave out `reporting.status_periods`, which only feeds the others.
7. Rename the tables to `tickets`, `dates`, `teams`, `daily_backlog` and `snapshot`.

## 2. Set up the model

In **Model view**, delete any relationships Power BI guessed, then create these. All are many-to-one with a single filter direction.

| From (many) | To (one) |
|---|---|
| `tickets[created_date]` | `dates[date]` |
| `tickets[team]` | `teams[team]` |
| `daily_backlog[date]` | `dates[date]` |
| `daily_backlog[team]` | `teams[team]` |

Then:

- Select `dates` and choose **Mark as date table**, using `date`.
- Sort `dates[month]` by `month_start`, and `dates[weekday]` by `weekday_number` (**Column tools > Sort by column**). Otherwise they sort alphabetically.
- Add the measures from [measures.md](measures.md).

Always use `teams[team]` and the columns in `dates` on charts and slicers, not the copies in the other tables.

## 3. Page 1: Overview

**Question it answers:** are we keeping up?

- Cards: Tickets logged, Open backlog, Resolution targets met %, Response targets met %, Median resolution hours
- Column chart: Tickets logged by `dates[month]`
- Line chart: Average daily backlog by `dates[month]`
- Slicers: `teams[team]` and `tickets[priority]`
- A text box: "Generated data for a fictional company, to 30 November 2026"

The priority slicer does not affect the backlog line, because `daily_backlog` has no priority. Turn that interaction off with **Format > Edit interactions**, or say so in the chart's title.

## 4. Page 2: Teams

**Question it answers:** which team needs help?

- Bar chart: Tickets per technician by `teams[team]`
- Bar chart: Resolution targets met % by `teams[team]`
- Table: team, Tickets logged, Missed deadlines, Median resolution hours, Average resolution hours, Reopened tickets, Reopen rate %
- Line chart: Average daily backlog by `dates[month]`, with `teams[team]` as the legend

## 5. Page 3: Problems

**Question it answers:** what should we fix first?

- Bar chart: Tickets logged by `tickets[category]`
- Bar chart: Repeat tickets by `tickets[title]`, with a **Top N** filter of 5
- Matrix: `dates[weekday]` in rows, `tickets[created_hour]` in columns, Tickets logged as values, with a background colour scale
- Column chart: Tickets per working day by `dates[weekday]`, filtered to `is_working_day` = True

## 6. Check and save

1. Clear every slicer.
2. Run `.\.venv\Scripts\python.exe -m scripts.check_figures` and compare each headline figure.
3. Save as `powerbi/helpdesk.pbix`.
