-- Views for Power BI. They hold the definitions in one place, use plain names,
-- show times in Harare, and leave out emails and password hashes.

CREATE SCHEMA reporting;

-- Working hours between two moments: Monday to Friday, 08:00 to 17:00, no holidays.
-- SECURITY DEFINER lets a report reader use it without access to the holidays table.
CREATE FUNCTION reporting.working_hours(start_at timestamptz, end_at timestamptz)
RETURNS numeric
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp
AS $$
    SELECT coalesce(sum(extract(epoch FROM greatest(
        least(end_at AT TIME ZONE 'Africa/Harare', day + interval '17 hours')
        - greatest(start_at AT TIME ZONE 'Africa/Harare', day + interval '8 hours'),
        interval '0'
    ))), 0) / 3600
    FROM generate_series(
        date_trunc('day', start_at AT TIME ZONE 'Africa/Harare'),
        end_at AT TIME ZONE 'Africa/Harare',
        interval '1 day'
    ) AS day
    WHERE extract(isodow FROM day) < 6
      AND NOT EXISTS (SELECT 1 FROM holidays WHERE holiday_date = day::date)
$$;

-- The moment the figures describe: the latest thing that happened to any ticket.
CREATE VIEW reporting.snapshot AS
SELECT max(created_at) AS as_of_utc, max(created_at) AT TIME ZONE 'Africa/Harare' AS as_of
FROM ticket_events;

-- One row for each stay in a status, rebuilt from the history.
CREATE VIEW reporting.status_periods AS
SELECT
    ticket_id,
    new_value AS status,
    created_at AS started_at,
    lead(created_at) OVER (PARTITION BY ticket_id ORDER BY event_id) AS ended_at  -- empty: still in it
FROM ticket_events
WHERE event_type IN ('created', 'status_changed');

CREATE VIEW reporting.teams AS
SELECT
    t.name AS team,
    count(s.staff_id) AS technicians
FROM teams t
LEFT JOIN staff s ON s.team_id = t.team_id AND s.role = 'technician' AND s.is_active
GROUP BY t.name;

-- One row for each day, so that quiet days still appear on a chart.
CREATE VIEW reporting.dates AS
SELECT
    day::date AS date,
    date_trunc('month', day)::date AS month_start,
    to_char(day, 'Mon YYYY') AS month,
    to_char(day, 'FMDay') AS weekday,
    extract(isodow FROM day)::integer AS weekday_number,
    extract(isodow FROM day) < 6
        AND NOT EXISTS (SELECT 1 FROM holidays WHERE holiday_date = day::date) AS is_working_day
FROM generate_series(
    (SELECT date_trunc('day', min(created_at) AT TIME ZONE 'Africa/Harare') FROM tickets),
    (SELECT as_of FROM reporting.snapshot),
    interval '1 day'
) AS day;

-- One row for each ticket. powerbi/measures.md explains every definition.
CREATE VIEW reporting.tickets AS
WITH finished_periods AS (
    SELECT ticket_id, status, reporting.working_hours(started_at, ended_at) AS hours
    FROM reporting.status_periods
    WHERE ended_at IS NOT NULL
),
time_spent AS (
    SELECT
        ticket_id,
        sum(hours) FILTER (WHERE status IN ('New', 'Assigned', 'In progress')) AS active_hours,
        sum(hours) FILTER (WHERE status = 'Waiting on user') AS waiting_hours
    FROM finished_periods
    GROUP BY ticket_id
),
changes AS (
    SELECT
        ticket_id,
        count(*) FILTER (WHERE new_value = 'Resolved') AS times_resolved,
        count(*) FILTER (WHERE old_value = 'Resolved' AND new_value = 'In progress') AS times_reopened
    FROM ticket_events
    WHERE event_type = 'status_changed'
    GROUP BY ticket_id
)
SELECT
    t.reference,
    t.title,
    requester.department,
    c.name AS category,
    coalesce(teams.name, 'No team') AS team,
    coalesce(assignee.full_name, 'Nobody yet') AS technician,
    coalesce(t.priority, 'Not set') AS priority,
    t.impact,
    t.urgency,
    t.status,
    t.status NOT IN ('Resolved', 'Closed') AS is_open,

    (t.created_at AT TIME ZONE 'Africa/Harare')::date AS created_date,
    extract(hour FROM t.created_at AT TIME ZONE 'Africa/Harare')::integer AS created_hour,
    t.created_at AT TIME ZONE 'Africa/Harare' AS created_at,
    t.first_responded_at AT TIME ZONE 'Africa/Harare' AS first_responded_at,
    t.resolved_at AT TIME ZONE 'Africa/Harare' AS resolved_at,
    t.response_due_at AT TIME ZONE 'Africa/Harare' AS response_due_at,
    t.resolution_due_at AT TIME ZONE 'Africa/Harare' AS resolution_due_at,

    -- Words, not true or false: Power BI treats an empty value as false, which
    -- would count tickets that are not due yet as missed.
    CASE
        WHEN t.response_due_at IS NULL THEN 'No target'
        WHEN t.first_responded_at <= t.response_due_at THEN 'Met'
        WHEN t.first_responded_at IS NOT NULL OR snapshot.as_of_utc > t.response_due_at THEN 'Missed'
        ELSE 'Not due yet'
    END AS response_result,
    CASE
        WHEN t.resolution_due_at IS NULL THEN 'No target'
        WHEN t.resolved_at <= t.resolution_due_at THEN 'Met'
        WHEN t.resolved_at IS NOT NULL
            OR coalesce(t.clock_paused_at, snapshot.as_of_utc) > t.resolution_due_at THEN 'Missed'
        ELSE 'Not due yet'
    END AS resolution_result,

    -- Working hours from logged to resolved, without time spent waiting on the
    -- user or sitting resolved before a reopening. Empty until it is resolved.
    CASE WHEN t.resolved_at IS NOT NULL
        THEN round(time_spent.active_hours, 2)::double precision END AS resolution_hours,
    round(coalesce(time_spent.waiting_hours, 0), 2)::double precision AS waiting_hours,

    coalesce(changes.times_resolved, 0) > 0 AS was_resolved,
    coalesce(changes.times_reopened, 0) > 0 AS was_reopened,

    -- The same department reported the same title in the 30 days before.
    coalesce(
        t.created_at - lag(t.created_at) OVER (
            PARTITION BY requester.department, lower(t.title) ORDER BY t.created_at, t.ticket_id
        ) <= interval '30 days',
        false
    ) AS is_repeat
FROM tickets t
CROSS JOIN reporting.snapshot
JOIN staff requester ON requester.staff_id = t.requester_id
JOIN categories c ON c.category_id = t.category_id
LEFT JOIN staff assignee ON assignee.staff_id = t.assignee_id
LEFT JOIN teams ON teams.team_id = t.team_id
LEFT JOIN time_spent ON time_spent.ticket_id = t.ticket_id
LEFT JOIN changes ON changes.ticket_id = t.ticket_id;

-- How many tickets each team had open at the end of each day.
-- A ticket counts under the team that has it now.
CREATE VIEW reporting.daily_backlog AS
WITH open_periods AS (
    SELECT p.started_at, p.ended_at, teams.name AS team
    FROM reporting.status_periods p
    JOIN tickets t ON t.ticket_id = p.ticket_id
    JOIN teams ON teams.team_id = t.team_id
    WHERE p.status NOT IN ('Resolved', 'Closed')
)
SELECT d.date, teams.name AS team, count(p.started_at) AS open_tickets
FROM reporting.dates d
CROSS JOIN teams
LEFT JOIN open_periods p
    ON p.team = teams.name
    AND p.started_at < (d.date + 1)::timestamp AT TIME ZONE 'Africa/Harare'
    AND (p.ended_at IS NULL OR p.ended_at >= (d.date + 1)::timestamp AT TIME ZONE 'Africa/Harare')
GROUP BY d.date, teams.name;
