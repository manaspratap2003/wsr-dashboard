"""On-demand Azure Boards snapshots using the initiating user's organisation PATs."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx

from .azure_http import AzureHttpClient, azure_object, azure_status
from .base import ConnectorUnavailable, HealthResult
from ..schemas import PullBatch, Ticket
from ..services.azure_accounts import PROJECTS, project_wit_base

# Test definitions and collaboration artefacts are not delivery tickets.
EXCLUDED_TYPES = {'Test Case', 'Test Plan', 'Test Suite', 'Shared Steps', 'Shared Parameter',
                  'Code Review Request', 'Code Review Response', 'Feedback Request', 'Feedback Response',
                  'Automated Test Case', 'Automated Testing Module'}
CATEGORIES = {
    'Proposed': 'open', 'New': 'open', 'To Do': 'open',
    'InProgress': 'active', 'Active': 'active', 'Committed': 'active',
    'Resolved': 'waiting', 'In Review': 'waiting',
    'Completed': 'completed', 'Closed': 'completed', 'Done': 'completed',
    'Removed': 'cancelled', 'Cancelled': 'cancelled'
}


def map_category(category_name, state_name=''):
    if not category_name:
        s = (state_name or '').lower()
        if any(term in s for term in ('closed', 'completed', 'done', 'released')):
            return 'completed'
        if any(term in s for term in ('removed', 'cancelled', 'canceled', 'abandoned')):
            return 'cancelled'
        if any(term in s for term in ('active', 'in progress', 'doing', 'committed')):
            return 'active'
        return 'open'
    normalized = category_name.strip()
    if normalized in CATEGORIES:
        return CATEGORIES[normalized]
    key = normalized.lower().replace(' ', '').replace('-', '')
    for cat_key, cat_val in CATEGORIES.items():
        if cat_key.lower().replace(' ', '').replace('-', '') == key:
            return cat_val
    return 'open'


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Azure returned a timestamp without a timezone')
    return result


def literal(value):
    return "'" + value.replace("'", "''") + "'"


async def together(*operations):
    """Cancel sibling requests before closing their shared HTTP client on failure."""
    tasks = [asyncio.create_task(operation) for operation in operations]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


class AzureDevOpsConnector:
    PAGE_SIZE = 10000
    BATCH_SIZE = 200

    def __init__(self, *, transport=None):
        self.transport = transport

    def connections(self, context):
        try:
            credentials = json.loads(context.credential or '{}')
            scope = json.loads(context.scope)
            if context.auth_type != 'personal_pat' or not credentials or set(credentials) != set(scope):
                raise ValueError()
            if any(key not in PROJECTS or key not in context.workstream_ids or scope[key] != PROJECTS[key] or not isinstance(token, str) or not token for key, token in credentials.items()):
                raise ValueError()
            return credentials
        except (ValueError, TypeError, AttributeError):
            raise ConnectorUnavailable('Save your personal Azure connections before pulling data.') from None

    async def request(self, client, method, url, token, **kwargs):
        # URLs are built exclusively from the server-owned PROJECTS allowlist.
        for attempt in range(3):
            try:
                response = await client.request(method, url, auth=('', token), **kwargs)
            except httpx.HTTPError:
                if attempt < 2:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                raise ConnectorUnavailable('Azure could not be reached. Check your network or VPN and try again.') from None
            if response.status_code in (429, 502, 503, 504) and attempt < 2:
                try:
                    delay = min(10, max(0.5, float(response.headers.get('retry-after', attempt + 1))))
                except ValueError:
                    delay = attempt + 1
                await asyncio.sleep(delay)
                continue
            status = azure_status(response)
            if status == 403:
                raise ConnectorUnavailable('Azure access denied. Check your PAT expiry, organisation, Work Items Read scope and project permissions.')
            if status == 404:
                raise ConnectorUnavailable('An Azure project or work item is unavailable to your account. No incomplete snapshot was saved.')
            if status != 200:
                raise ConnectorUnavailable(f'Azure request failed (HTTP {response.status_code}). Existing saved data was retained.')
            try:
                return azure_object(response)
            except ValueError:
                raise ConnectorUnavailable('Azure returned an invalid response. No incomplete snapshot was saved.') from None

    @staticmethod
    def values(data):
        values = data.get('value')
        if not isinstance(values, list):
            raise ConnectorUnavailable('Azure returned an incomplete response. Existing saved data was retained.')
        return values

    async def health(self, context):
        credentials = self.connections(context)
        async with AzureHttpClient(timeout=20, transport=self.transport) as client:
            for key, token in credentials.items():
                self.values(await self.request(client, 'GET', project_wit_base(key) + '/workitemtypes', token))
        return HealthResult(status='healthy')

    async def pull(self, context):
        credentials = self.connections(context)
        # Historical weeks use their end-of-week state; the current week uses now.
        cutoff = min(context.window_end, datetime.now(timezone.utc)) - timedelta(milliseconds=1)
        as_of = cutoff.astimezone(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        history = context.window_start.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
        count = 0
        semaphore = asyncio.Semaphore(8)
        async with AzureHttpClient(timeout=30, transport=self.transport) as client:
            async def project_pull(key, token):
                base = project_wit_base(key)
                types = [row['name'] for row in self.values(await self.request(client, 'GET', base + '/workitemtypes', token)) if row['name'] not in EXCLUDED_TYPES]
                if not types:
                    raise ConnectorUnavailable('Azure returned no delivery work item types for this project.')
                async def states(name):
                    async with semaphore:
                        data = await self.request(client, 'GET', base + '/workitemtypes/' + quote(name, safe='') + '/states', token)
                    mapping = {row['name']: map_category(row.get('category'), row.get('name')) for row in self.values(data)}
                    if not mapping:
                        raise ValueError('Empty state definitions')
                    return name, mapping
                maps = dict(await together(*(states(name) for name in types)))
                # Fetch all open backlog plus items changed in the six-week reporting cohort.
                clauses = []
                for name, mapping in maps.items():
                    terminal = [literal(state) for state, value in mapping.items() if value in {'completed', 'cancelled'}]
                    active = f"[System.State] NOT IN ({','.join(terminal)})" if terminal else '[System.Id] > 0'
                    clauses.append(f"([System.WorkItemType] = {literal(name)} AND ([System.ChangedDate] >= {literal(history)} OR {active}))")
                cursor = 0
                tickets = []
                while True:
                    query = f"SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project AND [System.Id] > {cursor} AND ({' OR '.join(clauses)}) ORDER BY [System.Id] ASC ASOF {literal(as_of)}"
                    data = await self.request(client, 'POST', base + '/wiql', token, params={'$top': self.PAGE_SIZE, 'timePrecision': 'true'}, json={'query': query})
                    rows = data.get('workItems')
                    if not isinstance(rows, list):
                        raise ValueError('Missing WIQL results')
                    ids = [row['id'] for row in rows]
                    if not ids:
                        break
                    if ids != sorted(set(ids)) or ids[0] <= cursor:
                        raise ValueError('Invalid Azure pagination')
                    cursor = ids[-1]
                    for offset in range(0, len(ids), self.BATCH_SIZE):
                        group = ids[offset:offset + self.BATCH_SIZE]
                        data = await self.request(client, 'POST', base + '/workitemsbatch', token, json={
                            'ids': group,
                            'asOf': as_of,
                            'errorPolicy': 'Fail',
                            'fields': [
                                'System.Id', 'System.Title', 'System.TeamProject', 'System.WorkItemType', 'System.State',
                                'System.CreatedDate', 'System.ChangedDate', 'System.AreaPath', 'System.IterationPath',
                                'System.AssignedTo', 'Microsoft.VSTS.Common.Priority', 'Microsoft.VSTS.Common.ActivatedDate',
                                'Microsoft.VSTS.Common.ClosedDate',
                                'System.Tags', 'System.Reason', 'System.Parent', 'Microsoft.VSTS.Common.Severity',
                                'Microsoft.VSTS.Scheduling.StoryPoints', 'Microsoft.VSTS.Scheduling.Effort', 'Microsoft.VSTS.Scheduling.Size',
                                'System.BoardColumn', 'System.BoardLane', 'System.BoardColumnDone'
                            ]
                        })
                        items = self.values(data)
                        if group and not items:
                            raise ConnectorUnavailable('Azure omitted work items from a batch. No incomplete snapshot was saved.')
                        valid_items = [item for item in items if item and isinstance(item, dict) and 'id' in item and 'fields' in item]
                        normalized = await together(*(normalize(item, key, token, maps) for item in valid_items))
                        valid_tickets = [ticket for ticket in normalized if ticket is not None]
                        tickets.extend(valid_tickets)
                        nonlocal count
                        count += len(valid_tickets)
                        if count > 100000:
                            raise ConnectorUnavailable('Azure reporting scope exceeds 100,000 work items. Narrow the project scope before importing.')
                        if context.report_progress:
                            await context.report_progress(count)
                    # Always ask for the next ID page, even if Azure returned fewer than requested.
                return tickets

            async def lifecycle(item, key, token, maps):
                revisions = []
                skip = 0
                while True:
                    async with semaphore:
                        data = await self.request(client, 'GET', project_wit_base(key) + f"/workitems/{item['id']}/revisions", token, params={'$top': 200, '$skip': skip})
                    page = self.values(data)
                    if not page:
                        break
                    revisions.extend(page)
                    skip += len(page)
                    if skip > 100000:
                        raise ValueError('Excessive work item revisions')
                started, closed, previous = None, None, None
                uncertain_start = False
                for revision in sorted(revisions, key=lambda row: row['rev']):
                    fields = revision['fields']
                    changed = timestamp(fields['System.ChangedDate'])
                    if changed > cutoff:
                        continue
                    state = maps.get(fields['System.WorkItemType'], {}).get(fields['System.State'])
                    if state is None:
                        # Old revisions can refer to retired workflow states. Do not invent a start date.
                        uncertain_start = True
                        state = 'open'
                    if previous in {'completed', 'cancelled'} and state not in {'completed', 'cancelled'}:
                        started, closed = None, None
                    if state in {'active', 'waiting'} and started is None:
                        started = changed
                    if state == 'completed' and previous != 'completed':
                        closed = changed
                    previous = state
                return (None, closed) if uncertain_start else (started, closed)

            async def normalize(item, key, token, maps):
                fields = item.get('fields', {})
                if not fields or 'System.TeamProject' not in fields:
                    return None
                if fields['System.TeamProject'].casefold() != PROJECTS[key]['project'].casefold():
                    return None
                kind = fields.get('System.WorkItemType', 'Task')
                state_map = maps.get(kind) or next((v for k, v in maps.items() if k.casefold() == kind.casefold()), {})
                state = state_map.get(fields.get('System.State'), 'unknown')
                created = timestamp(fields['System.CreatedDate'])
                if created > cutoff:
                    return None
                started = timestamp(fields['Microsoft.VSTS.Common.ActivatedDate']) if fields.get('Microsoft.VSTS.Common.ActivatedDate') else None
                closed = timestamp(fields['Microsoft.VSTS.Common.ClosedDate']) if fields.get('Microsoft.VSTS.Common.ClosedDate') else None
                if state == 'unknown' and closed:
                    state = 'completed'
                # Custom workflows may not maintain the standard lifecycle dates.
                if state == 'completed' and (closed is None or started is None):
                    try:
                        derived_start, derived_close = await lifecycle(item, key, token, maps)
                        started = derived_start or started
                        closed = derived_close or closed
                    except ConnectorUnavailable:
                        raise
                    except (KeyError, TypeError, ValueError):
                        pass
                if state == 'completed' and closed is None:
                    closed = timestamp(fields['System.ChangedDate']) if fields.get('System.ChangedDate') else cutoff
                if closed and closed > cutoff:
                    closed = None
                    if state == 'completed':
                        state = 'active'
                changed = timestamp(fields['System.ChangedDate']) if fields.get('System.ChangedDate') else None
                assigned_data = fields.get('System.AssignedTo')
                assigned_name = assigned_data.get('displayName') if isinstance(assigned_data, dict) else (str(assigned_data) if assigned_data else None)
                raw_priority = fields.get('Microsoft.VSTS.Common.Priority')
                priority = None
                if raw_priority is not None:
                    try:
                        priority = int(raw_priority)
                    except (ValueError, TypeError):
                        pass

                raw_tags = fields.get('System.Tags')
                tags = [t.strip() for t in raw_tags.split(';') if t.strip()] if isinstance(raw_tags, str) else []
                reason = str(fields.get('System.Reason')) if fields.get('System.Reason') else None

                raw_parent = fields.get('System.Parent')
                parent_id = None
                if raw_parent is not None:
                    try:
                        parent_id = int(raw_parent)
                    except (ValueError, TypeError):
                        pass

                severity_name = str(fields.get('Microsoft.VSTS.Common.Severity')) if fields.get('Microsoft.VSTS.Common.Severity') else None

                raw_points = fields.get('Microsoft.VSTS.Scheduling.StoryPoints') or fields.get('Microsoft.VSTS.Scheduling.Effort') or fields.get('Microsoft.VSTS.Scheduling.Size')
                story_points = None
                if raw_points is not None:
                    try:
                        story_points = max(0.0, float(raw_points))
                    except (ValueError, TypeError):
                        pass

                board_column = str(fields.get('System.BoardColumn')) if fields.get('System.BoardColumn') else None
                board_lane = str(fields.get('System.BoardLane')) if fields.get('System.BoardLane') else None
                raw_done = fields.get('System.BoardColumnDone')
                board_done = bool(raw_done) if raw_done is not None else None

                return Ticket(external_id=f"{PROJECTS[key]['organization']}:{item['id']}", workstream_id=key,
                    title=fields.get('System.Title', ''), work_item_type=kind, source_state=fields.get('System.State', state),
                    url=PROJECTS[key]['url'] + f"/_workitems/edit/{item['id']}", area_path=fields.get('System.AreaPath'), iteration_path=fields.get('System.IterationPath'),
                    kind='defect' if 'bug' in kind.casefold() else 'incident' if kind.casefold() == 'incident' else 'ticket',
                    state=state if state in {'open', 'active', 'waiting', 'completed', 'cancelled'} else 'unknown',
                    created_at=created, started_at=started, closed_at=closed if state == 'completed' else None,
                    changed_at=changed, assigned_to=assigned_name, priority=priority,
                    tags=tags, reason=reason, parent_id=parent_id, severity_name=severity_name,
                    story_points=story_points, board_column=board_column, board_lane=board_lane, board_done=board_done)

            try:
                projects = await together(*(project_pull(key, token) for key, token in credentials.items()))
                tickets = [ticket for project in projects for ticket in project]
                missing_cycles = sum(ticket.state == 'completed' and ticket.started_at is None for ticket in tickets)
                warnings = [f'{missing_cycles} completed work items have no verifiable start date and are excluded from cycle-time calculations.'] if missing_cycles else []
                unknown = sum(ticket.state == 'unknown' for ticket in tickets)
                if unknown:
                    warnings.append(f'{unknown} work items use retired workflow states. Their original states are saved; they are included as unresolved backlog and excluded from cycle-time calculations.')
                return PullBatch(complete=True, capabilities=['tickets'], covered_workstreams=list(credentials), warnings=warnings, tickets=tickets, snapshot_cutoff=cutoff)
            except ConnectorUnavailable:
                raise
            except (KeyError, TypeError, ValueError):
                raise ConnectorUnavailable('Azure data or workflow definitions could not be validated. Existing saved data was retained.') from None
