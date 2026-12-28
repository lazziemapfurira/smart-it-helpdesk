-- Tickets, the conversation on each one, and a history that cannot be rewritten.

-- The last ticket number used in each year, for references like HD-2027-00001.
CREATE TABLE ticket_counters (
    year         integer PRIMARY KEY,
    last_number  integer NOT NULL CHECK (last_number > 0)
);

CREATE TABLE tickets (
    ticket_id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reference           text NOT NULL UNIQUE CHECK (reference ~ '^HD-[0-9]{4}-[0-9]{5,}$'),
    requester_id        integer NOT NULL REFERENCES staff,
    category_id         integer NOT NULL REFERENCES categories,
    title               text NOT NULL CHECK (btrim(title) <> ''),
    description         text NOT NULL CHECK (btrim(description) <> ''),
    impact              text NOT NULL CHECK (impact IN ('Whole company', 'One department', 'One person')),
    urgency             text NOT NULL CHECK (urgency IN ('High', 'Medium', 'Low')),
    status              text NOT NULL DEFAULT 'New' CHECK (
        status IN ('New', 'Assigned', 'In progress', 'Waiting on user', 'Resolved', 'Closed')
    ),
    assignee_id         integer REFERENCES staff,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    first_responded_at  timestamptz,
    resolved_at         timestamptz,
    closed_at           timestamptz,

    -- These four stay empty until phase 2 calculates them.
    priority            text CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
    team_id             integer REFERENCES teams,
    response_due_at     timestamptz,
    resolution_due_at   timestamptz,

    -- The status and the other columns must always tell the same story.
    CONSTRAINT only_new_tickets_are_unassigned CHECK (
        (status = 'New') = (assignee_id IS NULL)
    ),
    CONSTRAINT resolved_time_matches_status CHECK (
        (status IN ('Resolved', 'Closed')) = (resolved_at IS NOT NULL)
    ),
    CONSTRAINT closed_time_matches_status CHECK (
        (status = 'Closed') = (closed_at IS NOT NULL)
    )
);

CREATE INDEX tickets_requester_idx ON tickets (requester_id);
CREATE INDEX tickets_status_idx ON tickets (status);

CREATE TABLE ticket_comments (
    comment_id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id    integer NOT NULL REFERENCES tickets,
    author_id    integer NOT NULL REFERENCES staff,
    -- No default on purpose: the code must always say whether it is private.
    is_internal  boolean NOT NULL,
    body         text NOT NULL CHECK (btrim(body) <> ''),
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ticket_comments_ticket_idx ON ticket_comments (ticket_id);

CREATE TABLE ticket_events (
    event_id    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id   integer NOT NULL REFERENCES tickets,
    actor_id    integer REFERENCES staff,  -- empty means the system did it
    event_type  text NOT NULL,
    old_value   text,
    new_value   text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ticket_events_ticket_idx ON ticket_events (ticket_id);

-- History is only ever added to. PostgreSQL runs this function before any
-- attempt to change or remove events, and the error cancels the attempt.
CREATE FUNCTION refuse_event_changes() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'ticket_events rows cannot be changed or deleted';
END;
$$;

CREATE TRIGGER ticket_events_are_permanent
BEFORE UPDATE OR DELETE OR TRUNCATE ON ticket_events
FOR EACH STATEMENT EXECUTE FUNCTION refuse_event_changes();
