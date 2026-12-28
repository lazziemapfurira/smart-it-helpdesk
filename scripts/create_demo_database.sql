-- One-time setup for Phase 3: a database for generated tickets, and an account
-- that can only read reports from it.
-- Run it with psql as the postgres administrator (docs/commands.md has the command).
-- It is safe to run again: anything that already exists is left in place,
-- and you are simply asked to set the reader's password again.

\set ON_ERROR_STOP on

-- 1. The account that Power BI uses. It can log in and nothing more.
SELECT 'CREATE ROLE helpdesk_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'helpdesk_reader')
\gexec

-- A second safeguard: its connections start in read-only mode.
ALTER ROLE helpdesk_reader SET default_transaction_read_only = on;

\echo
\echo 'Choose a NEW password for the reporting account, helpdesk_reader:'
\password helpdesk_reader

-- 2. The database, owned by the app account like the other two.
SELECT 'CREATE DATABASE helpdesk_demo OWNER helpdesk_app ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'helpdesk_demo')
\gexec

-- 3. Only the owner, administrators and the reader can connect. What the
--    reader may see is granted when the demo data is built.
REVOKE ALL ON DATABASE helpdesk_demo FROM PUBLIC;
GRANT CONNECT ON DATABASE helpdesk_demo TO helpdesk_reader;

\echo
\echo 'Done. helpdesk_demo is ready.'
