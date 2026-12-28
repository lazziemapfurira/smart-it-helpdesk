-- Every alert that has been sent, so the same one never goes out twice.
CREATE TABLE alerts_sent (
    alert_id    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id   integer NOT NULL REFERENCES tickets,
    deadline    text NOT NULL CHECK (deadline IN ('First response', 'Resolution')),
    alert_type  text NOT NULL CHECK (alert_type IN ('Due soon', 'Overdue')),
    -- Part of the rule below, because a deadline that moves after a pause is a new deadline.
    due_at      timestamptz NOT NULL,
    sent_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT each_alert_is_sent_once UNIQUE (ticket_id, deadline, alert_type, due_at)
);
