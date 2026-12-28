-- Who works at the company, and what a ticket can be about.

CREATE TABLE teams (
    team_id  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name     text NOT NULL UNIQUE
);

CREATE TABLE categories (
    category_id  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         text NOT NULL UNIQUE,
    sort_order   integer NOT NULL  -- the order shown on the request form
);

CREATE TABLE staff (
    staff_id       integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name      text NOT NULL CHECK (btrim(full_name) <> ''),
    -- Lower case only, so Tino@ and tino@ cannot become two accounts.
    email          text NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash  text NOT NULL,  -- never the password itself
    role           text NOT NULL CHECK (role IN ('requester', 'technician', 'admin')),
    department     text NOT NULL,
    team_id        integer REFERENCES teams,
    is_active      boolean NOT NULL DEFAULT true,
    created_at     timestamptz NOT NULL DEFAULT now(),
    -- A technician always belongs to a support team. A requester never does.
    CONSTRAINT team_matches_role CHECK (
        role = 'admin' OR (role = 'technician') = (team_id IS NOT NULL)
    )
);
