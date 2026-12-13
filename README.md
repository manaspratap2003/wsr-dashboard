# WSR Dashboard

WSR Dashboard is 5Flow's internal weekly status reporting workspace. Teams can pull Azure Boards data for a selected reporting week, review delivery metrics and workstreams, record weekly notes and checks, and export an editable PowerPoint report.

## Features

- Weekly delivery overview, project scorecards, customer ticket and regression matrices, and workstream views.
- Per-user Azure DevOps connections, manual data pulls, source health, and import history.
- Report preview and editable PowerPoint export from the same saved reporting data.
- Local account sign-in, optional company OIDC, and optional AI-generated reporting commentary.

## Quick start

Install Python 3 and Docker with Compose. Start Docker, then run the following from the project root.

```sh
python3 scripts/setup.py
docker compose up --build
```

The setup script generates a root `.env` with local secrets and initial login credentials. It preserves an existing `.env`.

- Application at http://localhost:7777
- API docs at http://localhost:8000/docs
- PostgreSQL at localhost port 5433

The initial account is in root `.env` under `BOOTSTRAP_EMAIL` and `BOOTSTRAP_PASSWORD`. Existing accounts retain their database password hash when environment values change. Use the account CLI to reset a password. For additional development accounts, set `SEED_USERS` (comma-separated `email:Display Name` entries) and `SEED_USER_PASSWORD` in the private root `.env`. These settings create missing users on startup. Rotate development passwords before reusing a development database in production.

`docker compose down` stops the stack and retains its database and report volumes. `docker compose ps` displays service health. `npm start` and `npm run dev` are convenience wrappers for Compose.

## Architecture

- `frontend/` contains the React and TypeScript application, built with Vite and served by Nginx in Docker.
- `backend/` contains the FastAPI service, PostgreSQL models and Alembic migrations, source adapters, and tests.
- `backend/renderer/` contains the Node.js PowerPoint renderer.
- `docs/` covers [Azure Boards setup](docs/AZURE_DEVOPS.md), [project structure](docs/FOLDER_STRUCTURE.md), and [implementation status](docs/PROJECT_STATUS.md).

## One environment file

All private settings live in root `.env`. `.env.example` documents the supported keys. FastAPI and local Vite read that root file. Compose passes backend settings to FastAPI and only the safe proxy settings to Nginx. The browser uses relative `/api` requests. Keep credentials out of `VITE_*` variables because Vite exposes those variables to client bundles. [Vite environment guidance](https://vite.dev/guide/env-and-mode.html)

Compose routes the backend to the `db` service on port 5432. Native development and tests can use `DATABASE_HOST=127.0.0.1` and `DATABASE_PORT=5433` from the same root file.

Change `.env` and recreate the affected service to apply settings, for example `docker compose up -d --force-recreate backend`. Restarting alone keeps the container's existing environment. Rebuild images after code or dependency changes.

## API health and data pulls

The API status page shows application availability, PostgreSQL readiness, cached source health, import progress, saved counts and pull history. It refreshes status metadata every five seconds and more frequently during a pull. Hidden pages pause those checks. Reading status does not fetch provider records.

**Check APIs** explicitly runs registered adapters' lightweight connectivity/authentication checks. Health results expire after `HEALTH_MAX_AGE_SECONDS` (default 300). Unconfigured sources, missing adapters and unverified health are labelled accordingly.

**Pull data** explicitly starts a fresh import for the selected reporting week. It fetches configured adapters, validates complete batches, saves successful source snapshots to PostgreSQL and updates report metrics. Per-source progress appears while the request is active. Failed sources retain their previous saved data. Concurrent pulls are prevented by a database lock. There is no automatic reporting-data import.

Azure DevOps is the supported connector. Set up your own PAT from Azure DevOps in the dashboard. Additional sources require an adapter and configuration support.

Implement and register the provider adapters using [the integration guide](backend/INTEGRATIONS.md). Azure Boards is integrated; Jira, ServiceNow and Service Portal remain to be integrated. Labelled sample periods are present while `SEED_DEMO_DATA=true`. Empty and live periods receive no fallback sample metric values.

## Accounts and company SSO

Every signed-in account has equal access to this internal workspace. Manual login uses Argon2 password hashes, revocable HttpOnly sessions, origin checks and CSRF tokens.

```sh
docker compose exec backend python -m app.cli create-user --email person@company.com --name 'Person Name'
docker compose exec backend python -m app.cli set-password --email person@company.com
```

Both commands prompt privately for a password. SSO uses OIDC when `OIDC_ISSUER`, `OIDC_CLIENT_ID` and `OIDC_CLIENT_SECRET` are supplied. Optionally restrict domains through `OIDC_ALLOWED_DOMAINS`. The development callback is `http://localhost:7777/api/auth/sso/callback`. A verified email claim is required. SSO remains disabled until configured.

## Reports and persistent storage

Weekly notes and checks are stored separately by reporting period. Optimistic version checks protect edits from silent overwrites. The backend builds the slide document used by both UI preview and export.

Each PowerPoint export stores an immutable snapshot, private PPTX and checksum. PostgreSQL persists in `wsr-postgres`, and presentations persist in `wsr-reports`. The backend renderer has independent Node dependencies. Container restarts preserve both volumes.

## Cleanup and recovery

Container logs rotate at 10 MB with three files per service. Interrupted pulls and old unfinished exports recover to a failed state after their deadline, allowing a new explicit attempt. Report cleanup defaults to a dry run and protects all ready reports:

```sh
docker compose exec backend python -m app.maintenance
docker compose exec backend python -m app.maintenance --apply --older-than-days 30
```

Applied cleanup removes only aged, unreferenced PPTX/temp artifacts and expired session/login-attempt rows. It retains reporting records, valid sessions and ready presentation files. Backup retention for the database and export volume should be agreed before production use.

## Verification and development

Local frontend development requires Node.js 22.12 or later.

```sh
npm run test:backend
docker compose exec backend alembic check
npm --prefix frontend ci
npm --prefix frontend run build
```

Backend tests use an isolated database ending in `_test`. Docker images exclude `.env`, local dependencies, caches and report output. The backend runs as an unprivileged user.

For frontend hot reload against the container backend, stop the frontend container with `docker compose stop frontend`, then run `npm --prefix frontend run dev`. Stop that local process before starting the frontend container again.

[Folder structure review](docs/FOLDER_STRUCTURE.md) explains the organization and research. [Project status](docs/PROJECT_STATUS.md) lists completed work, remaining integrations and launch steps.

## Personal Azure connections

Choose **Connect Azure** from the homepage or open **API status → Source health → Azure DevOps → Manage PATs**. Each user saves their own organisation-scoped Work Items Read PAT separately for Dragonfly and Mediabox. Tokens are encrypted on the backend, never returned by the API, and may be replaced or disconnected by their owner. **Check access** explicitly verifies project access without importing reporting records. Azure pulls use only the initiating user’s saved credentials, with no shared/environment PAT fallback. The Azure Boards reporting adapter is registered. Click **Pull data** to fetch fresh delivery records, save an authoritative reporting snapshot in PostgreSQL, and recalculate the dashboard. Imported reporting data and presentations remain shared across the workspace.

## Project sections in PowerPoint

The deck adds evidence slides based on the saved reporting data. A combined overview comes first, followed by separate Dragonfly and Mediabox sections, each with its own delivery summary, six-week trend chart, and scope/data-quality notes. Project metrics come from filtered saved Azure records, including independent median cycle times. The preview and exported PPT use the same slide document. Missing project data remains unavailable and project-specific warnings identify stale data or uncertain lifecycle dates. Existing saved downloads retain their original snapshots.

### Overview reporting filters

Use **Calendar** to switch the reporting week and **Application** to scope Overview to Dragonfly or Mediabox. The application filter changes the dashboard view. The WSR deck continues to include the full selected reporting week.

Overview and the project deep dive share the Delivery Scorecard and Customer Ticket Matrix. SC and customer counts are shown side by side because the reporting windows and populations can differ. Sample data is labeled. Live customer counts use saved Azure records with customer evidence or configured project classification rules.

The Regression Matrix is also in the WSR PowerPoint. CT stands for Continuous Testing and measures the percentage of recorded regressions caught before escape. Live rates require quality telemetry from an adapter. Missing quality measurements appear as a dash.
