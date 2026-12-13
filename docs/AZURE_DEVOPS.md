# Azure DevOps Boards integration

Use the app at http://localhost:7777. Sign in, open Connect Azure, save your organisation-scoped Work Items Read PAT for each project, and check access. Select the reporting week, then click Pull data. Every pull creates fresh upstream requests; startup, metadata polling and health checks never import reporting records.

## Projects and scope

- Dragonfly maps to workstream `df`, organisation `sgsintl`, project `SGSCO.Dragonfly`.
- Mediabox maps to workstream `mb`, organisation `sgsco-cft`, project `Mediabox`.

The adapter uses fixed server-owned project URLs and sends each user-owned PAT only to its matching organisation. There is no environment or shared PAT fallback. Credentials are encrypted in PostgreSQL and omitted from API responses, logs, request URLs and snapshot payloads.

The first version imports delivery work items across each entire project and all area paths, including Bugs, Tasks, User Stories, Features, Epics and custom delivery types. Counts represent work items, not unique parent-level deliverables. Confirm this scope with the report owner before using totals as an accepted business KPI.

Excluded types are Test Case, Test Plan, Test Suite, Shared Steps, Shared Parameter, Automated Test Case, Automated Testing Module, Code Review Request/Response and Feedback Request/Response. Testing definitions are not treated as completed delivery work, nor used to fabricate test execution or regression metrics.

## Reporting and dates

Historical weeks use WIQL ASOF and matching batch `asOf` reads, just before midnight following the selected week in the report timezone. The current week is capped at the time the explicit pull starts. ID-based pagination continues until an empty page. Work item details are fetched in batches of at most 200 with errorPolicy Fail. Missing records, failed pages, invalid mappings or denied access fail the Azure source and retain the previous snapshot.

The cohort includes all unresolved backlog, regardless of age, plus items changed in the six-week reporting window. Azure workflow categories map Proposed to open, InProgress to active, Resolved to waiting, Completed to completed and Removed to cancelled. Standard activation/completion dates are used when present; paginated revisions recover missing dates for completed records. Reopened items have no completion date in their unresolved snapshot. Revisions after the reporting cutoff are ignored.

Retired state names can remain on historical/open items even when they are absent from current workflow definitions. Those without a completion date are preserved as unknown unresolved records, included in backlog, and flagged. Ambiguous retired states with a completion date fail the import rather than inventing a completion mapping. Retired states within revision history make a derived start uncertain; those records are excluded from cycle-time calculations unless a standard activation date is available. Warnings are saved and visible in Source health.

Cycle time remains the existing median activation-to-completion measure for completions in the previous 30 days. It is based only on records with verifiable dates. Each item contributes its latest completion as of the selected cutoff; repeated close/reopen events are not separate throughput events. The six-week chart follows this item-level snapshot convention. Agree any alternative event-based reporting definition before changing this behavior.

## Database and shared workspace

The existing SourceSnapshot JSON payload stores normalized records, titles, original states, work item types, URLs, area/iteration paths, lifecycle dates, covered workstreams and warnings. PullRun records the initiating user, selected week, progress, outcome and record count. The ReportPeriod dataset stores calculated live metrics and slide inputs. No relational schema migration is required for these additive JSON fields.

The database transaction saves a complete Azure batch only after both requested projects succeed. A changed or removed PAT during the pull invalidates the save. A failed source retains its previous saved snapshot. If a user imports just one connected project, records previously saved for another project are retained, explicitly marked stale, and accompanied by a warning. Imported data and presentations are shared among signed-in workspace users, while tokens remain private to their owner.

Unavailable source capabilities remain null. Boards data alone does not supply verified regression detection, test automation/flakiness, effort, capacity, utilisation, client incident visibility or production release defect attribution. These metrics require their actual input contracts and subsequent integrations.

Requests use explicit timeouts, bounded concurrency for metadata/revisions, limited transient-error retries, a maximum 100,000-item snapshot and the root PULL_TIMEOUT_SECONDS deadline. Polling reads saved status only. The local root env allows up to 600 seconds for a full pull; a normal initial two-project import completed in about 32 seconds.

## Validation

A successful real import for week ending 2026-11-06 persisted 5,861 records (Dragonfly 2,433, Mediabox 3,428). It calculated 150 completions (Dragonfly 26, Mediabox 124), 131 opened items and 4,885 unresolved backlog items. The source notes identify 251 completed cohort records without verifiable cycle starts and 23 unresolved legacy-state records. These counts include the project/type scope described above and have not been approved against the senior’s official reporting query.

Final verification also exercised the authenticated pull endpoint through Nginx, confirmed database-backed values after refresh, checked both projects healthy, and rendered 12 editable slides from the live snapshot with the 150-completion total. The frontend build, 34 backend tests and Alembic schema check pass; Docker services are healthy.

Automated tests cover pagination beyond short pages, batch completeness, historical cutoffs, reopened items, revision pagination, retired states, empty-project zero totals, throttling, credential isolation, fixed destination hosts, safe errors, token changes during imports and preservation of another project’s saved records.

Microsoft API references:
- https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/wiql/query-by-wiql?view=azure-devops-rest-7.1
- https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/work-items/get-work-items-batch?view=azure-devops-rest-7.1
- https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/work-item-type-states/list?view=azure-devops-rest-7.1
- https://learn.microsoft.com/en-us/rest/api/azure/devops/wit/revisions/list?view=azure-devops-rest-7.1
