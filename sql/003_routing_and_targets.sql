-- The rules for routing and deadlines, kept as data so they can change without new code.

-- Which team first receives each category. One rule for each category.
CREATE TABLE routing_rules (
    category_id  integer PRIMARY KEY REFERENCES categories,
    team_id      integer NOT NULL REFERENCES teams
);

-- How many working hours each priority allows.
CREATE TABLE sla_targets (
    priority          text PRIMARY KEY CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
    response_hours    integer NOT NULL CHECK (response_hours > 0),
    resolution_hours  integer NOT NULL,
    CONSTRAINT resolution_is_not_before_response CHECK (resolution_hours >= response_hours)
);

-- Days that do not count as working days.
CREATE TABLE holidays (
    holiday_date  date PRIMARY KEY,
    name          text NOT NULL CHECK (btrim(name) <> '')
);
