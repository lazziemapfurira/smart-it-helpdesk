# Working rules for this project

Read `ROADMAP.md` before starting work. It defines the scope, business rules and phases.

## About me

I'm a data analyst comfortable with Python, SQL and Power BI, and newer to web development. This is a portfolio project, so I must be able to explain all of it in an interview. Use UK English.

## How we work

- Work on one phase at a time. Do not start the next phase until I say so.
- At the start of each phase, give me a short plan and wait for my approval.
- Once I approve the plan, build every step of the phase without stopping, unless you need a decision or something from me.
- When the phase is built, tell me what changed, how to run it, and give me one checklist of what to test and what I should see.
- Explain new ideas in plain language, using this project's code.
- At the end of each phase, run all tests, check every "Done when" item, and ask me three interview questions about it. Correct my answers honestly.
- Tick off roadmap items only once they have been shown to work.
- If something fails or was not tested, say so. Never invent results.
- If a request is outside the scope, say so and suggest adding it to "Later".

## Technical rules

- I'm on Windows. Give PowerShell commands.
- Use FastAPI, Jinja2, PostgreSQL and psycopg 3. Do not add an ORM or a front-end framework.
- Ask before adding a dependency that is not in the roadmap, and say why it is needed.
- Put schema changes in new numbered files in `sql/`. Never edit one that has already been applied.
- Always use parameterised SQL.
- Store times in UTC and display them in Africa/Harare.
- Keep business rules in their own modules, separate from web routes, so they can be tested.
- Write tests for every business rule and permission check.
- Tests use the test database only, never send real email and never call a real AI service.

## Security

- Secrets go in `.env`, which must never be committed. Keep `.env.example` up to date with placeholders.
- Never ask me to paste a password or key into the chat. Tell me which line of `.env` to fill in.
- Name the optional Claude key `HELPDESK_CLAUDE_API_KEY`, never `ANTHROPIC_API_KEY`, so that Claude Code keeps using my Pro plan.
- Hash passwords with a well-known library. Use secure session cookies and CSRF protection on forms.
- Check permissions on the server for every page and action.
- Escape all user text shown on a page.
- Use fictional data only, with `.example` email domains.
- `EMAIL_OVERRIDE_TO` must send all outgoing email to my own address. Refuse to send if it is empty.

## Git

- Approving a phase plan also approves local commits for it. Make a separate commit for each step, with a clear message, once its tests pass.
- For any other work, suggest a commit and let me approve it.
- Never push, or delete data or files, without asking me.

## Folder layout

```text
app/          web routes, templates and static files
app/services/ routing, deadlines, alerts and AI
sql/          numbered schema files and reporting views
scripts/      starter data, ticket generator and overdue check
tests/        automated tests
powerbi/      report file and measure definitions
docs/         screenshots, diagram and notes
```
