-- One-time setup: creates the app's database account and its two databases.
-- Run it with psql as the postgres administrator (the README has the command).
-- It is safe to run again: anything that already exists is left in place,
-- and you are simply asked to set the app password again.

\set ON_ERROR_STOP on

-- 1. An ordinary account for the app. It can log in, but it cannot create
--    databases or other accounts.
SELECT 'CREATE ROLE helpdesk_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'helpdesk_app')
\gexec

-- 2. psql asks for the new password twice without showing it. It hashes the
--    password first, so the plain text never reaches the server or its logs.
\echo
\echo 'Choose a NEW password for the app account, helpdesk_app:'
\password helpdesk_app

-- 3. Two databases, both owned by the app account. CREATE DATABASE has no
--    IF NOT EXISTS option, so we only generate the command when it is needed.
SELECT format('CREATE DATABASE %I OWNER helpdesk_app ENCODING ''UTF8'' TEMPLATE template0', name)
FROM (VALUES ('helpdesk_dev'), ('helpdesk_test')) AS wanted(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = wanted.name)
\gexec

-- 4. By default every account may connect to a new database. Remove that, so
--    only the owner and administrators can get in.
REVOKE ALL ON DATABASE helpdesk_dev FROM PUBLIC;
REVOKE ALL ON DATABASE helpdesk_test FROM PUBLIC;

\echo
\echo 'Done. These databases are ready:'
SELECT datname AS database, pg_get_userbyid(datdba) AS owner, pg_encoding_to_char(encoding) AS encoding
FROM pg_database
WHERE datname IN ('helpdesk_dev', 'helpdesk_test')
ORDER BY datname;
