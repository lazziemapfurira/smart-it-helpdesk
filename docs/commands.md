# Command guide

Every command here is for PowerShell on Windows. In VS Code, open a terminal with **Terminal > New Terminal**.

## Go to the project folder first

The other commands only work from this folder. If you opened it in VS Code, the terminal normally starts here.

```powershell
cd C:\Users\<your-name>\Desktop\Projects\smart-it-helpdesk
```

## Open the app

1. Run this:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```

2. Wait for `Application startup complete.`
3. Open <http://127.0.0.1:8000> in a browser.

The terminal stays busy while the app runs, and you cannot type a new command in it. That is normal. For other commands, open a second terminal.

## Shut down the app

1. Click inside the terminal where the app is running.
2. Press **Ctrl+C**.
3. The app has stopped when you can type commands again.

Closing the browser tab does not stop the app. After it stops, a page that is already open stays on screen until you refresh it.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The app does not need to be running, but PostgreSQL does. Look for `passed` on the last line.

## Check PostgreSQL

It starts with Windows, so you should not need to start it yourself.

```powershell
Get-Service *postgres*
```

You should see `Running`.

## See the tables in pgAdmin

pgAdmin 4 is a desktop app for looking inside PostgreSQL. It comes with the PostgreSQL installer.

1. Press the **Windows** key, type `pgAdmin 4` and open it.
2. The first time only, right-click **Servers** and choose **Register > Server**. Name it `Helpdesk`. On the **Connection** tab, enter host `localhost`, port `5432`, maintenance database `helpdesk_dev`, username `helpdesk_app` and the `DB_PASSWORD` value from `.env`, without the quotes. Click **Save**.
3. On the left, open **Helpdesk > Databases > helpdesk_dev > Schemas > public > Tables**.
4. Right-click a table, such as `staff`, and choose **View/Edit Data > All Rows**.

If a new table or row is missing, right-click **Tables** and choose **Refresh**, or view the rows again. Look, but do not edit or delete: changes made here skip the ticket history.

## Open the development database

This asks for the app password, which stays hidden as you type. Type `\q` to leave.

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U helpdesk_app -d helpdesk_dev
```

Useful things to type once it is open:

| Command | What it shows |
|---|---|
| `\dt` | All the tables |
| `\d tickets` | The columns and rules of one table |
| `SELECT * FROM tickets;` | Rows, as in any SQL tool. Remember the semicolon. |

## Update the tables

Run this whenever a new file appears in `sql/`. It is safe to run again: files already applied are skipped.

```powershell
.\.venv\Scripts\python.exe -m scripts.apply_sql
```

## Add the starter data

Adds the fictional teams, categories, routing rules, targets, holidays and staff. It is safe to run again: anything already there is left alone.

```powershell
.\.venv\Scripts\python.exe -m scripts.add_starter_data
```

## Route old tickets

Gives open tickets logged before Phase 2 a priority and a team. New tickets get both automatically, so you need this only once.

```powershell
.\.venv\Scripts\python.exe -m scripts.route_old_tickets
```

## Set deadlines on old tickets

Gives open tickets logged before deadlines existed their due times, counted from when they were logged. New tickets get them automatically, so you need this only once. Add the starter data first, because the holidays come from there.

```powershell
.\.venv\Scripts\python.exe -m scripts.set_old_deadlines
```

## Check for overdue tickets

Emails an alert for each ticket that is due soon or overdue, once per deadline. Every email goes to your own address, set on the `EMAIL_OVERRIDE_TO` line of `.env`.

See what would be sent, without sending anything:

```powershell
.\.venv\Scripts\python.exe -m scripts.check_overdue --preview
```

Send the alerts:

```powershell
.\.venv\Scripts\python.exe -m scripts.check_overdue
```

## Check automatically every 15 minutes

This sets up a task in Windows Task Scheduler. It runs only while you are logged in and the computer is awake.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\schedule_check.ps1
```

See the last few runs:

```powershell
Get-Content logs\check_overdue.log -Tail 5
```

Run it now, without waiting:

```powershell
Start-ScheduledTask -TaskName 'Smart IT Helpdesk overdue check'
```

Stop it for good:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\schedule_check.ps1 -Remove
```

## Set the demo password

All the fictional staff share one password. Put it on the `DEMO_PASSWORD` line of `.env`, save, then run this. Run it again whenever you change the password.

```powershell
.\.venv\Scripts\python.exe -m scripts.set_demo_passwords
```

Then log in at <http://127.0.0.1:8000/login> with any of these:

| Role | Email |
|---|---|
| Requester | `rudo.example@musasaridge.example` |
| Technician | `tariro.sample@musasaridge.example` |
| Admin | `farai.demo@musasaridge.example` |

## Build the demo data for Power BI

The generated tickets live in their own database, `helpdesk_demo`, so they never mix with yours or trigger alerts.

**Once only**, create the database and the read-only account. This asks for your `postgres` password first, then for a new password for the reader, twice:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -d postgres -f scripts\create_demo_database.sql
```

Put the reader's password on the `REPORTING_DB_PASSWORD` line of `.env`. Then fill the database. Running this again rebuilds the same tickets:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_demo_data
```

Print the figures to compare with Power BI:

```powershell
.\.venv\Scripts\python.exe -m scripts.check_figures
```

[powerbi/build-guide.md](../powerbi/build-guide.md) explains how to build the report.

## See what changed in Git

```powershell
git status
git log --oneline
```

If the log fills the screen, press **q** to leave it.

## If something goes wrong

| What you see | What to do |
|---|---|
| The browser cannot reach the page | The app is not running. Open it again. |
| An error about the address or port 8000 already being used | The app is probably already running in another terminal. Use that one, or stop it with Ctrl+C. |
| `python.exe` is not recognised | You are probably in the wrong folder. Go to the project folder first. |
| The page says "Database not connected" | Check that PostgreSQL is running. |
| `... is missing. Add it to .env` | Open `.env` and fill in the setting it names. |

First-time setup is in the [README](../README.md).
