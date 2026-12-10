# Deployment and migration

## Existing installations

Stop the old application before upgrading. Back up the real SQLite database with SQLite’s backup API or `.backup`, or use `pg_dump --format=custom` against a dedicated PostgreSQL database. Verify restore into a separate destination. Record the previous release and keep its archive with the backup. Do not start the previous service on a migrated database. Roll back with the old archive and the corresponding pre-migration backup.

Migration 011 records former staff roles in `retired_privileges` and gives those accounts the same learner access as registered users. IDs and password hashes are retained. Old staff sessions must sign in again. Existing classes, requests, enrollments, curriculum and questions are retained as historical records. No new classroom workflow can be started. Active previously assigned sessions can still complete. Historic curriculum visibility is preserved. Files in the release contain sanitized seed data.

## HTTPS hosting

The existing Render Docker Blueprint runs Streamlit with PostgreSQL. The default is deterministic teaching. No service has been deployed from this workspace. Use authorized repository access, a Render workspace and a persistent PostgreSQL service such as Neon.

1. Put the release source in an authorized repository the Render workspace can access. Omit local copies of learner databases and populated environment files.
2. Provision a dedicated Neon database. Store its connection string as Render's secret `DATABASE_URL`. Keep the generated `STREAMLIT_SERVER_COOKIE_SECRET`.
3. Create the web service from `render.yaml`. Verify the migration and startup logs, then open the assigned HTTPS link on a separate network.
4. Verify guest access, direct registration, saved progress across devices, and redeployment with the laptop offline. Perform and verify a backup restore before using real learner data.

Render Free and Neon Free have a $0 base cost within their respective quotas. Render free instances sleep after inactivity and have ephemeral application storage. An externally hosted database is needed for persistent progress. [Render free tier](https://render.com/docs/free) · [Neon pricing](https://neon.com/pricing)

Keep `LEARNING_GAP_AI_PROVIDER=offline` for the free preview. For locally installed Ollama, configure `LEARNING_GAP_AI_PROVIDER=ollama` and the desired model. Hosted inference is opt-in and requires a trusted HTTPS provider and server-side credentials. Never send keys to the browser. The public environment does not require a local AI model.

## Backups

Set a trusted PostgreSQL connection string in the process environment. Use `pg_dump --format=custom --no-owner --no-acl` and restore into a distinct database with `pg_restore --exit-on-error`. Confirm row counts, foreign keys, learner sign-in and progress. Store backups holding real data in an appropriately restricted location.
