# Project status and remaining work

The local application runs as a Docker Compose stack. Its reporting workflow, storage, account sign-in and PowerPoint generation work end to end. Live upstream data remains dependent on the API adapters and company-specific configuration.

## Completed

- Docker images for the frontend and backend, with PostgreSQL as the third service. The frontend serves built assets through Nginx. Startup waits for database and backend health.
- One root `.env`, including the existing local login and encryption secrets. Service-folder environment files have been removed. Frontend container settings and browser assets exclude backend secrets.
- Persistent PostgreSQL and presentation volumes. Database migrations run on backend startup.
- Required sign-in, real manual authentication and session restoration, OIDC integration points and equal workspace access.
- Persisted workstreams, week-specific notes and review checks, plus conflict protection for concurrent edits.
- Explicit data pull orchestration, complete-batch validation, duplicate-pull prevention, per-source progress, partial failures and saved pull history.
- API health/status page with backend/database availability, honest pending/unknown provider states, explicit Check APIs and Pull data actions, and live metadata polling.
- Backend-generated editable PowerPoint files and immutable report snapshots. The UI previews the same slide document used for export.
- Cleanup of the legacy standalone server/UI, independent renderer dependencies, bounded Docker logs, interrupted-operation recovery and dry-run orphan-file cleanup.

## Verification

- Frontend production build passes.
- Thirty-seven backend tests pass inside Docker against an isolated PostgreSQL test database.
- Alembic detects no unapplied model changes.
- Browser checks pass for containerized login, status metadata polling, explicit pull results, server PowerPoint downloads, light/dark themes and mobile/tablet/desktop status layouts.
- Tests verify that metadata reads and health checks do not import provider records. A separate slow test adapter exposes progress before the original pull request finishes.
- Browser asset and container-environment checks find no backend secret values exposed through the frontend.
- Full stack recreation retains saved accounts, sessions and presentation downloads through persistent volumes.

## Required for real source data

### 1. Implement the remaining source adapters

Azure DevOps Boards is integrated and registered. Jira, ServiceNow and Service Portal remain unimplemented. Add provider code under `backend/app/connectors`, implement lightweight `health()` and fully paginated `pull()` methods, and register each instance. Additional providers require a credential configuration flow and pull API support. Azure uses each user’s encrypted PATs through the UI instead of root env credentials.

Start with one source and one workstream. Confirm that a manual pull agrees with an approved export from that source. Test permission failures, rate limits, empty results, reopened items and more than one result page before enabling the other sources. Detailed contracts and examples are in `backend/INTEGRATIONS.md`.

### 2. Confirm the data contract with the report owner

Agree project/team mappings, reporting scope, cancelled/reopened handling, client/severity mappings and the seven-day reporting cutoff. The current cycle-time implementation uses median Started-to-Completed days over a 30-day completion window. Validate that choice against the senior's report expectations.

Provide authoritative test/defect, effort and capacity data for the non-ticket KPIs. Preserve one source per population so the same test suite, timesheet or roster is not counted twice. Onboarding duration, detailed regression-suite breakdowns and a full staffing roster still need their actual input contracts and corresponding report sections if they are required to match the draft.

### 3. Finish the management inputs and report acceptance

The current risk/decision slide uses the existing two review items. A full risk register with owner, mitigation and due date still needs an agreed input UI/source if the senior expects that detail. Confirm the precise required PowerPoint layouts, row limits, workstream coverage and missing-data wording against an accepted example report.

Run the generated deck alongside the current reporting process for at least one complete reporting cycle. Check that the selected week, source records, dashboard metrics and slide values reconcile. Keep sample periods clearly labelled until that check is complete.

### 4. Connect company SSO

Supply the actual OIDC issuer, client ID, client secret, callback and allowed domains. Test the provider's verified-email/identity claims, sign-out, failed login and session expiration against the company tenant. The SSO path exists, but no external identity provider has been configured or verified in this workspace.

## Before external hosting

Choose a company-approved host/domain, add HTTPS, set the public URLs and secure-cookie mode, and verify the provider callback. Agree backups for PostgreSQL, presentation files and the credential encryption key, then test restoring them. Local named volumes provide persistence; off-machine backup and disaster recovery still need an operational arrangement.

## Useful follow-ups

Add CI using the existing build and test commands after choosing the repository host. Generate frontend types from the settled OpenAPI contracts. Split the frontend state provider into smaller hooks if the application grows, and extract feature styles during the next styling pass. These improvements can follow the first reconciled live report.

## Recommended next action

Azure has been imported for the week ending 6 November 2026. Review the delivery-type scope and legacy workflow warnings with the report owner, then reconcile that week against the approved reporting query. That validates the database import, live status display, calculations and PowerPoint output using actual company data before expanding coverage.

## Personal Azure connections

The homepage now has a Connect Azure shortcut. The API status page includes separate Dragonfly and Mediabox PAT connections owned by the current signed-in user, encrypted storage, replacement/disconnection, and explicit live access checks. The reporting pull context selects only that user’s credentials and rejects changed credentials before saving. The Boards reporting adapter is implemented and has successfully imported both real projects. Imported reporting data stays shared in the workspace.

## Azure live import verification

The first successful manual import saved 5,861 normalized delivery work items for the week ending 6 November 2026 (Dragonfly 2,433; Mediabox 3,428), with 150 completions in that reporting week. The snapshot includes open backlog plus six weeks of recently changed items. Source warnings identify 251 completed cohort records without verifiable cycle starts and 23 unresolved records with retired workflow states. These are recorded explicitly; missing QA, capacity and effort metrics remain unavailable instead of retaining sample values. See `docs/AZURE_DEVOPS.md` for scope, persistence and limitations.

## Project presentation sections

The editable presentation includes: a combined overview, contiguous Dragonfly and Mediabox sections with independent metrics/charts/data-quality notes, followed by the existing reporting sections. Per-project statistics are derived from saved records, and no new Azure import occurs during preview or export. The frontend selects the available slides dynamically and the export endpoint validates selections against the actual slide document. A live 18-slide report was generated through the authenticated API and the six new slides were rendered and visually checked.

## Normal-user flow and compact Azure setup verification

The PAT forms now appear only inside a dialog opened from the Azure DevOps card in Source health. An unconnected user sees Connect Azure DevOps, while a connected user sees Manage PATs. Saving/checking a PAT refreshes connection metadata and the workspace. The dialog renders outside the animated page container, remains within the viewport, isolates background controls, traps keyboard focus, and restores focus to the opener when Escape closes it.

A regression test provisions a fresh normal user, signs in, saves both personal PATs through public endpoints, runs the actual Azure adapter with deterministic HTTP responses for two distinct selected weeks, exports both 18-slide decks, checks the combined/project values and dates, and confirms export does not call upstream APIs. Existing ownership tests verify another user cannot use or remove these tokens.

Live verification also signed in through the deployed application, re-saved the owner's own existing PATs, checked both projects, pulled the week ending 30 October 2026, and generated/downloaded the selected-week deck through normal endpoints. It saved 5,827 records and reported 13 Dragonfly plus 92 Mediabox completions. The 6 November dataset remained unchanged.

A separate browser session used a temporary normal account to verify sign-in, both PAT save forms in the source-card dialog, close/focus behavior, selecting 30 October, and downloading an 18-slide deck. Inspection of that actual browser download verified 105 combined completions, 13 Dragonfly and 92 Mediabox completions, the selected date, and three editable charts. Dummy UI PATs were not used for a live pull. The browser account, its PATs, sessions, temporary reports and downloaded verification file were removed afterward. The regression suite has 37 passing tests, the frontend production build passes, and Docker services are healthy.
