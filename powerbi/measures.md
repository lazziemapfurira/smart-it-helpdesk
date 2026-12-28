# Dashboard measures

Every figure on the dashboard is defined here in plain words. The definitions that need logic, such as working hours, live in the SQL views in [sql/006_reporting.sql](../sql/006_reporting.sql), so Power BI only has to count and summarise.

**The data is generated.** The figures show how the reporting works, not facts about a real company. It covers 1 December 2025 to 30 November 2026.

## Definitions

| Measure | What it means |
|---|---|
| Tickets logged | How many tickets were created |
| Open backlog | Tickets not yet Resolved or Closed when the data stops |
| Resolution targets met % | Of tickets whose result is known, the share resolved on time |
| Response targets met % | Of tickets whose result is known, the share answered on time |
| Median resolution hours | The middle ticket: half took less time, half took more |
| Average resolution hours | Total hours divided by tickets. Shown beside the median to explain the difference. |
| Missed deadlines | Tickets resolved late, or still open and past their due time |
| Tickets per technician | Tickets logged, divided by active technicians in the team |
| Reopened tickets | Tickets that went from Resolved back to In progress at least once |
| Reopen rate % | Reopened tickets, as a share of tickets resolved at least once |
| Repeat tickets | The same department reported the same title in the 30 days before |
| Repeat share % | Repeat tickets, as a share of all tickets |
| Tickets per working day | Tickets logged on working days, divided by the number of working days |
| Average daily backlog | Tickets open at the end of each day, averaged over the days shown |

## Rules worth knowing

- **Hours are working hours:** Monday to Friday, 08:00 to 17:00, without holidays.
- **Resolution hours leave out** time in Waiting on user, and time spent Resolved before a reopening. This matches how the deadline works.
- **"Not due yet" is left out of the percentages.** Those tickets could still be met or missed.
- **A ticket counts under the team that has it now,** even if another team had it first.
- **Repeats depend on titles matching.** Real people word things differently, so on real data this would miss some repeats.

## The DAX

Create a table called `Measures` (**Home > Enter data > Load**) and add these with **New measure**.

```dax
Tickets logged = COUNTROWS ( tickets )
```

```dax
Open backlog = CALCULATE ( [Tickets logged], tickets[is_open] = TRUE () ) + 0
```

```dax
Resolution targets met % =
DIVIDE (
    CALCULATE ( [Tickets logged], tickets[resolution_result] = "Met" ),
    CALCULATE ( [Tickets logged], tickets[resolution_result] IN { "Met", "Missed" } )
)
```

```dax
Response targets met % =
DIVIDE (
    CALCULATE ( [Tickets logged], tickets[response_result] = "Met" ),
    CALCULATE ( [Tickets logged], tickets[response_result] IN { "Met", "Missed" } )
)
```

```dax
Median resolution hours = MEDIAN ( tickets[resolution_hours] )
```

```dax
Average resolution hours = AVERAGE ( tickets[resolution_hours] )
```

```dax
Missed deadlines = CALCULATE ( [Tickets logged], tickets[resolution_result] = "Missed" ) + 0
```

```dax
Tickets per technician = DIVIDE ( [Tickets logged], SUM ( teams[technicians] ) )
```

```dax
Reopened tickets = CALCULATE ( [Tickets logged], tickets[was_reopened] = TRUE () ) + 0
```

```dax
Reopen rate % =
DIVIDE (
    [Reopened tickets],
    CALCULATE ( [Tickets logged], tickets[was_resolved] = TRUE () )
)
```

```dax
Repeat tickets = CALCULATE ( [Tickets logged], tickets[is_repeat] = TRUE () ) + 0
```

```dax
Repeat share % = DIVIDE ( [Repeat tickets], [Tickets logged] )
```

```dax
Tickets per working day =
DIVIDE (
    CALCULATE ( [Tickets logged], dates[is_working_day] = TRUE () ),
    CALCULATE ( COUNTROWS ( dates ), dates[is_working_day] = TRUE () )
)
```

```dax
Average daily backlog =
AVERAGEX (
    VALUES ( dates[date] ),
    CALCULATE ( SUM ( daily_backlog[open_tickets] ) )
)
```

Format the four measures ending in `%` as percentages with one decimal place, and the hours with one or two.

## Checking the figures

This prints the same figures using SQL, through the same read-only account that Power BI uses:

```powershell
.\.venv\Scripts\python.exe -m scripts.check_figures
```

Clear all slicers before comparing.
