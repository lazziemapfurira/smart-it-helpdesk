-- When the resolution clock stopped, for tickets that are Waiting on user.
ALTER TABLE tickets ADD COLUMN clock_paused_at timestamptz;

-- Tickets already waiting: the history says when that began.
UPDATE tickets t
SET clock_paused_at = coalesce(
    (
        SELECT max(e.created_at) FROM ticket_events e
        WHERE e.ticket_id = t.ticket_id AND e.new_value = 'Waiting on user'
          AND e.event_type = 'status_changed'
    ),
    t.updated_at
)
WHERE t.status = 'Waiting on user';

ALTER TABLE tickets ADD CONSTRAINT clock_is_paused_only_while_waiting CHECK (
    (status = 'Waiting on user') = (clock_paused_at IS NOT NULL)
);
