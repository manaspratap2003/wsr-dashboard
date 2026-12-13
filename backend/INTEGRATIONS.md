# Source adapter contract

Implement each provider in `app/connectors/` and register its instance in `app/connectors/registry.py`. Azure Boards (`ado`) is the active source. The fixture source list retains labels for Jira, ServiceNow and Service Portal so existing workspaces can still show them. Reporting records are fetched exclusively inside `POST /api/pulls`. `POST /api/status/check` calls the separate optional health method. Status polling reads saved metadata only.

```python
from .base import PullContext, HealthResult
from ..schemas import PullBatch

class JiraConnector:
    async def health(self, context: PullContext) -> HealthResult:
        # Make a lightweight auth/connectivity request without importing records.
        raise NotImplementedError('Implement the health request')

    async def pull(self, context: PullContext) -> PullBatch:
        # Create a fresh request to the provider here. Fetch every result page.
        # Map provider project/team fields to stable context.workstream_ids.
        # Normalize lifecycle timestamps and collect the requested full cohort.
        # Return PullBatch(complete=True, capabilities=[...], tickets=records).
        raise NotImplementedError('Implement the Jira API requests')
```

An additional provider needs a configuration flow, a registered adapter, and its source ID added to the pull API contract. Azure credentials are configured as per-user PATs in the dashboard.

Register it with `registry.register('jira', JiraConnector())`. Use async HTTP requests with explicit timeouts, restricted provider hosts, approved read operations and complete pagination. Authentication credentials are available only to the adapter as `context.credential`, with `auth_type` and `username`. Keep them out of exceptions and logs. Context credential values are excluded from its representation.

## Fetch scope

Each context includes `base_url`, `scope`, source ID, selected reporting period, six-week `window_start`/`window_end` boundaries and known workstream IDs. Return all tickets created or completed in the requested history interval **plus the open backlog**, including open tickets created before the interval. Preserve enough lifecycle fields for the chosen report cutoff. Filter out unrelated projects and teams. Configure the mapping from upstream project/team IDs to the app's workstream IDs in your adapter or scope parser.

`PullBatch` is the authoritative replacement snapshot for that source and selected report period. A page failure must fail the source pull. Set `complete=True` only after the full result has been received and validated. Never truncate records to a single page. The backend accepts up to 100,000 tickets and 100,000 effort entries per source batch and explicitly rejects larger batches. Raise these validated limits if your actual volume requires it.

## Normalized data

The Pydantic models in `app/schemas.py` describe the exact schema and validation. `Ticket` requires a stable external ID, known workstream ID, timezone-aware creation time and normalized state. Completed tickets require a close timestamp. Reopened tickets must clear their old close timestamp. Optional fields support cycle time, production defects, client mapping, severity, SLA breaches and active work duration. An optional canonical ID links confirmed duplicates across systems. Sources are processed in stable source-ID order when overlapping canonical IDs are present.

Capabilities explicitly declare what a successful source snapshot covers. A valid zero is different from a source that supplies no such capability. Supported values are `tickets`, `incidents`, `quality`, `effort`, `capacity`, `clients` and `releases`.

`EffortEntry` values must cover the selected reporting week and use a consistent activity category. Use `Rework` for the rework numerator. Quality and capacity aggregates must match the selected release or reporting cohort. Use `quality_by_workstream` for application-level quality rows, keyed by the same workstream IDs used for tickets. Provide `quality` for a separate authoritative workspace total when available. Otherwise the workspace uses the sum of the per-application cohorts. CT reports caught / (caught + escaped). Avoid sending the same test suite, roster or timesheet records from multiple sources. The backend sums those inputs across sources, so choose one authoritative source for each population.

Provider-derived history cannot reconstruct a past backlog if the source omits lifecycle changes. Retrieve appropriate revisions or events when reporting historical states. The normalized snapshot is the adapter's assertion of the correct selected-period cohort.

## Failure handling

Raise a provider or validation error if required pages, permissions or fields are missing. The application sanitizes general adapter errors in client responses and retains the previous saved dataset. An adapter-specific, user-readable failure can use `ConnectorUnavailable` with a safe message. Respect rate-limit retry headers within the overall pull deadline. The app does not retry whole pulls automatically.

## Testing

Use `application.state.connectors.register(...)` in tests to inject a deterministic adapter. Existing tests demonstrate fresh request counts, 450+ record snapshots, failures and overlapping requests. Do not enable a test adapter in the runtime registry or label fixture records as live source data.


## Live health and progress

Return `HealthResult(status='healthy')`, `degraded`, `unreachable` or `unknown` from a lightweight `health(context)` method. Health checks are user-triggered and never call `pull()` as a fallback. Exceptions are sanitized. Healthy status expires after the configured health lifetime.

During a long paginated pull, call `await context.report_progress(normalized_record_count)` after each page when the callback is present. The count must be a nonnegative integer up to the batch limit and should increase with each page. Source states are queued, fetching, fetched, then succeeded after database publication. The API status page can see those durable states before the original pull request completes. Final source snapshots are still published only after validation.

## Personal Azure DevOps access

Azure PATs are entered in the UI in the Manage PATs dialog on the Azure DevOps source-health card. Each signed-in user has separate encrypted credentials for Dragonfly (`df`, organisation `sgsintl`, project `SGSCO.Dragonfly`) and Mediabox (`mb`, organisation `sgsco-cft`, project `Mediabox`). `/api/azure` lists only connection metadata. PUT/DELETE `/api/azure/{df|mb}` save/replace/remove the current user’s token; POST `/api/azure/{df|mb}/check` explicitly checks Work Items read access against the fixed project endpoint. No endpoint returns the token. The tokens never enter browser storage, root env, URLs or response errors.

The Azure reporting adapter is implemented in `app/connectors/azure.py` and registered by default. Its `PullContext` uses `auth_type=personal_pat`, `credential` containing a JSON map of workstream ID to PAT and `scope` containing the matching fixed project definitions. Only the initiating user’s saved projects are included. There is no fallback to the root env or shared source PAT. New adapters must parse these maps and send each token only to its corresponding fixed Azure organisation. Saving credentials and checking access do not import reporting records. The generic Check APIs action verifies each saved Azure project using the same lightweight access-check service as the per-project buttons. Neither imports reporting records.

Imported datasets and reports remain shared with all signed-in workspace users. Removing a token prevents its future use but retains already imported data and reports. A pull whose credential was replaced or removed before saving is rejected. Real credentials have been used to import both projects successfully. Scope and legacy workflow warnings still require report-owner review. Use HTTPS at deployment, retain the root credential encryption key securely, and rotate/revoke PATs in Azure as needed.

Azure batch records now preserve title, work item type, source state, link, area path and iteration path alongside lifecycle fields. `covered_workstreams` initializes real zero totals for successfully queried empty projects. `warnings` identifies uncertain lifecycle data and `stale_workstreams` marks data retained from an unconnected project. The save layer preserves those project records and marks freshness stale rather than silently deleting another user’s previously imported project data.
