# Smart IT Helpdesk: roadmap

A web helpdesk for a **fictional** Harare company, Musasa Ridge Distributors. Staff log IT requests, tickets route themselves to the right team, overdue tickets trigger email alerts, Power BI shows performance, and AI suggests a category and reply that a person must approve.

**Budget:** $0. The only optional cost is the Claude API in phase 4.

## Stack

| Part | Choice |
|---|---|
| Web app | Python 3.12 or later, FastAPI, Jinja2 templates, plain CSS |
| Database | PostgreSQL, using psycopg 3 and numbered SQL files (no ORM, so the SQL is visible) |
| Overdue checks | A Python script run by Windows Task Scheduler |
| Email | Gmail SMTP with an app password |
| Dashboard | Power BI Desktop |
| AI | Gemini free tier by default, Claude API optional, chosen by one setting |
| Tests | pytest; GitHub Actions from phase 5 |

## Business rules

**Statuses:** New, Assigned, In progress, Waiting on user, Resolved, Closed. A resolved ticket can be reopened.

**Default routing**

| Category | Team |
|---|---|
| Hardware, Printing | Service Desk |
| Network | Infrastructure |
| Software, Email | Applications |
| Access and accounts, Security | Security and Access |
| Other, Not sure | Service Desk, for manual sorting |

**Priority** comes from impact (how many people are affected) and urgency (how badly work is blocked). The requester never picks P1 to P4 directly.

| | High urgency | Medium urgency | Low urgency |
|---|---|---|---|
| **Whole company** | P1 | P2 | P3 |
| **One department** | P2 | P3 | P3 |
| **One person** | P3 | P3 | P4 |

**Targets, in working hours**

| Priority | First response | Resolution |
|---|---|---|
| P1 | 1 | 4 |
| P2 | 2 | 9 |
| P3 | 4 | 27 |
| P4 | 9 | 45 |

- Working hours are Monday to Friday, 08:00 to 17:00, Africa/Harare, excluding dates in a `holidays` table.
- The resolution clock pauses while a ticket is Waiting on user.
- Routing rules and targets live in database tables, not in code.

## Main tables

- `staff`: requesters, technicians and admins, with role, team and department
- `teams`, `categories`, `routing_rules`, `sla_targets`, `holidays`
- `tickets`: reference, requester, category, impact, urgency, priority, team, assignee, status, timestamps and due times
- `ticket_events`: every change, with who, when, old value and new value. Rows are only ever added.
- `ticket_comments`: public replies and internal notes, kept separate
- `alerts_sent`: stops the same alert going out twice
- `ai_suggestions` (phase 4): suggestion, provider, model, prompt version, and the person's decision

---

## Phase 0: Setup

- [x] Install Python, PostgreSQL, Git and VS Code
- [x] Create the virtual environment, folder structure, `.gitignore`, `.env.example` and README stub
- [x] Create separate development and test databases
- [x] Add a home page that confirms the database connection

**Done when:** one command starts the app, `pytest` passes, and `.env` is ignored by Git.

**Be able to explain:** why secrets stay out of Git.

## Phase 1: Core tickets

- [x] SQL files for the tables, plus a small set of starter data
- [x] Request form with validation and a "Not sure" category
- [x] Ticket references such as `HD-2027-00001`, safe when two people submit together
- [x] Staff login with hashed passwords and roles
- [x] Technician queue with search and filters
- [x] Ticket page: assign, change status, reply, add an internal note
- [x] Requesters can see only their own tickets and never see internal notes
- [x] Every change recorded in `ticket_events`

**Done when:** a ticket goes from New to Closed in the browser with a complete history, and tests prove that one requester cannot open another's ticket.

**Be able to explain:** the table relationships, and why there is an audit trail.

## Phase 2: Routing, deadlines and alerts

- [x] Priority calculated from impact and urgency
- [x] Automatic team routing from `routing_rules`
- [x] Response and resolution due times in working hours
- [x] Clock pauses during Waiting on user
- [ ] `check_overdue.py` sends "due soon" and "overdue" emails, once each per ticket and deadline
- [x] Safety setting that sends every email to your own address
- [x] Task Scheduler runs the check every 15 minutes and writes a log

**Done when:** tests cover a ticket logged on Friday at 16:30, one spanning a public holiday and one that was paused, and a real overdue alert reaches your inbox.

**Be able to explain:** how a P2 logged late on Friday gets its deadline.

## Phase 3: Data and Power BI

- [ ] Generate about 2,000 fictional tickets over 12 months, using a fixed seed so results repeat
- [ ] Include realistic patterns, such as Monday peaks, repeat printer faults and one overloaded team
- [ ] Create a `reporting` schema with SQL views and a read-only database user
- [ ] Document each measure's definition
- [ ] Page 1, Overview: volume, open backlog, targets met, median resolution time
- [ ] Page 2, Teams: workload, missed deadlines, reopened tickets
- [ ] Page 3, Problems: top categories, repeat issues, busiest times
- [ ] Write three findings, each with a recommended action

**Done when:** the headline Power BI figures match SQL queries run directly on the database.

**Be able to explain:** why median resolution time is usually fairer than the average.

**Checkpoint: publish to GitHub here.** The project is already worth showing, even without AI.

## Phase 4: AI with human approval

- [ ] One provider interface with four settings: `off`, `fake` (for tests), `gemini` and `claude`
- [ ] AI returns a category, a short reason and a draft reply in a fixed, validated format
- [ ] Technician must approve, edit or reject; nothing is sent automatically
- [ ] Emails and phone numbers are masked before text is sent to the AI
- [ ] Ticket text is treated as data, so instructions inside a ticket are ignored
- [ ] If the AI is slow, down or over its limit, the ticket still works normally
- [ ] Every suggestion and decision is logged

**Testing it honestly**

- [ ] Write about 100 new tickets by hand, in varied and messy wording, and label them **before** running the AI
- [ ] Do not reuse the generated tickets; their wording makes the test too easy
- [ ] Compare the AI with a simple keyword rule on the same tickets
- [ ] Report accuracy overall and by category, and show the common mistakes

**Done when:** the app still works with AI set to `off`, and the README shows the measured results, good or bad.

**Be able to explain:** why a person approves replies, and what the AI gets wrong.

## Phase 5: Publish

- [ ] README with the problem, screenshots, architecture diagram, setup steps, results and limits
- [ ] State clearly that the company and tickets are fictional
- [ ] GitHub Actions runs the tests on every push
- [ ] Scan the full Git history for secrets before making the repository public
- [ ] Record a 2 to 3 minute demo: submit, route, alert, dashboard, AI approval
- [ ] Add it to the portfolio page and LinkedIn
- [ ] Practise explaining each phase without notes

**CV lines: fill in only with measured results**

- Built an IT helpdesk web app in Python and PostgreSQL with automatic routing, working-hours deadlines and email alerts, tested with [N] automated tests.
- Designed a three-page Power BI dashboard on [N] simulated tickets, covering backlog, missed deadlines and team workload.
- Added AI ticket suggestions with human approval, scoring [X]% on [N] hand-labelled test tickets against [Y]% for keyword rules.

## Not in scope

Mobile app, live chat, file attachments, paid hosting, Microsoft 365 integration, and AI that replies by itself. Put new ideas under "Later" and finish the current phase first.

## Later

- Expected completion date: a technician can set one with a reason, for jobs that will take longer than the target. It sits beside the target and never replaces it.
