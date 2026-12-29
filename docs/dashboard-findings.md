# Dashboard findings

**Give Applications more capacity, fix the warehouse label printer, and add cover on Monday mornings.** These are the three changes the dashboard supports most clearly.

The dashboard covers 2,000 helpdesk tickets logged from December 2025 to November 2026.

> The company and its tickets are fictional. The data was generated for this project, with some patterns built in on purpose, including Monday peaks, a repeat printer fault and one overloaded team. The findings show how the dashboard brings those patterns to light. They are not results from a real business.

## Are we keeping up?

![Overview page](screenshots/dashboard-overview.png)

**On volume, yes. On speed, not fully.** The average daily backlog stayed between 16 and 23 open tickets in every month. However, only 78.9% of tickets met their resolution target and 80.4% met their response target.

## 1. Applications needs more capacity

![Teams page](screenshots/dashboard-teams.png)

**What the data shows**

- Applications received 32% of tickets (638 of 2,000) but had 65% of missed deadlines (270 of 418).
- It met 57.2% of its resolution targets. The other three teams met between 86.8% and 90.2%.
- It received 638 tickets and has one technician. Service Desk received 361 for each of its two.
- It had the largest average backlog in every month, the slowest median resolution time (25.5 hours) and the highest reopen rate (9.5%).

**Recommended action**

1. Move simple, common Applications requests to Service Desk, with short written guides.
2. Train a second person to cover Applications.
3. If targets are still missed after three months, use the figures to support a case for another technician.

**How to tell if it worked:** resolution targets met rises from 57.2% towards the other teams' level, without their results falling.

**What this does not prove:** workload is the likely cause, but Applications tickets may also be harder to solve. Compare ticket types and priorities before hiring.

## 2. Fix the warehouse label printer

![Problems page](screenshots/dashboard-problems.png)

**What the data shows**

- "Warehouse label printer: paper jam" was logged 54 times, about once a week.
- 52 of those were repeats, more than four times the next issue, which had 12. A repeat means the same department reported the same title in the 30 days before.

**Recommended action**

1. Log one main problem for the printer instead of treating each jam as a new fault.
2. Check the labels, rollers and cleaning routine, and have the printer serviced.
3. If jams continue, compare the cost of a replacement with the time lost to repeated call-outs.

**How to tell if it worked:** paper jam tickets fall from about one a week to one a month or fewer.

**What this does not prove:** the tickets show how often the fault returns, not why. The printer needs a physical check before anyone buys a new one.

## 3. Add cover on Monday mornings

**What the data shows**

- Mondays average 11.7 tickets per working day. Tuesday to Friday average between 6.2 and 7.5.
- The busiest hour of the week is Monday from 08:00 to 09:00, with 112 tickets over the year.
- Across all working days, 38% of tickets arrive between 08:00 and 10:00.

**Recommended action**

1. Keep Monday mornings free of meetings, planned maintenance and leave where possible.
2. Have one person sort and assign new tickets from 08:00 to 10:00.
3. Move routine work to Thursday or Friday, when fewer tickets arrive.

**How to tell if it worked:** more tickets logged on Mondays meet their response target.

**What this does not prove:** the dashboard shows when tickets arrive, not whether Monday tickets are answered late. Check response targets by weekday before changing the rota.

## What to do first

| Order | Action | Why |
|---|---|---|
| 1 | Service the label printer | A small, clear fix for a fault that returns every week |
| 2 | Protect Monday mornings | Needs a rota change, not new spending |
| 3 | Support Applications | The biggest benefit, but it needs training and time |

## How the figures were defined

- **Percentages** are rounded.
- **Tickets per technician** divides a team's tickets by its number of technicians.
- **Working-day figures** leave out weekends and public holidays, which removes 22 of the 2,000 tickets.
- **Full measure definitions** are in [`powerbi/measures.md`](../powerbi/measures.md).
