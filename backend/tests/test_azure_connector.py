import asyncio
import json
from datetime import datetime, timezone

import httpx
import pytest

from app.connectors.azure import AzureDevOpsConnector
from app.connectors.base import ConnectorUnavailable, PullContext
from app.services.azure_accounts import PROJECTS
from app.services.metrics import aggregate


def context(keys=('df',)):
    return PullContext(source_id='ado', base_url='https://dev.azure.com', scope=json.dumps({key: PROJECTS[key] for key in keys}), auth_type='personal_pat', username='', credential=json.dumps({key: 'private-' + key for key in keys}), period='2026-11-06', window_start=datetime(2026, 9, 26, tzinfo=timezone.utc), window_end=datetime(2026, 11, 7, tzinfo=timezone.utc), workstream_ids=('df', 'mb'))


def item(identity, state='Active', **extra):
    return {'id': identity, 'fields': {'System.Title': 'Delivery work', 'System.TeamProject': 'SGSCO.Dragonfly', 'System.WorkItemType': 'Bug', 'System.State': state, 'System.CreatedDate': '2026-10-01T00:00:00Z', 'System.ChangedDate': '2026-11-02T00:00:00Z', **extra}}


def metadata(request):
    if request.url.path.endswith('/workitemtypes'):
        return {'value': [{'name': 'Bug'}, {'name': 'Test Case'}]}
    if request.url.path.endswith('/states'):
        return {'value': [{'name': 'New', 'category': 'Proposed'}, {'name': 'Active', 'category': 'InProgress'}, {'name': 'Released', 'category': 'Completed'}, {'name': 'Removed', 'category': 'Removed'}]}


def test_pagination_batching_cutoff_credentials_and_reopened_dates():
    queries, batch_sizes, calls = [], [], []
    def handler(request):
        calls.append(request)
        assert request.headers['authorization'] == httpx.BasicAuth('', 'private-df')._auth_header
        data = metadata(request)
        if data is not None: return httpx.Response(200, json=data)
        body = json.loads(request.content)
        if request.url.path.endswith('/wiql'):
            query = body['query']; queries.append(query)
            assert "ASOF '2026-11-06T23:59:59.999Z'" in query
            assert '[System.WorkItemType] = \'Test Case\'' not in query
            assert 'Released' in query
            # Short pages must not be mistaken for completion.
            ids = [1, 2] if '[System.Id] > 0 ' in query else [3] if '[System.Id] > 2 ' in query else []
            return httpx.Response(200, json={'workItems': [{'id': identity} for identity in ids]})
        if request.url.path.endswith('/workitemsbatch'):
            batch_sizes.append(len(body['ids']))
            records = [item(identity, **{'Microsoft.VSTS.Common.ClosedDate': '2026-10-10T00:00:00Z'}) for identity in body['ids']]
            return httpx.Response(200, json={'value': records})
        raise AssertionError(request.url.path)
    connector = AzureDevOpsConnector(transport=httpx.MockTransport(handler)); connector.BATCH_SIZE = 1
    batch = asyncio.run(connector.pull(context()))
    assert len(queries) == 3 and batch_sizes == [1, 1, 1]
    assert len(batch.tickets) == 3
    assert all(ticket.closed_at is None for ticket in batch.tickets)
    assert all(ticket.external_id.startswith('sgsintl:') for ticket in batch.tickets)
    assert batch.covered_workstreams == ['df']


def test_custom_workflow_history_pages_and_selected_week():
    revision_calls = []
    def handler(request):
        data = metadata(request)
        if data is not None: return httpx.Response(200, json=data)
        if request.url.path.endswith('/wiql'):
            ids = [] if '[System.Id] > 1 ' in json.loads(request.content)['query'] else [{'id': 1}]
            return httpx.Response(200, json={'workItems': ids})
        if request.url.path.endswith('/workitemsbatch'):
            return httpx.Response(200, json={'value': [item(1, 'Released')]})
        if request.url.path.endswith('/revisions'):
            skip = int(request.url.params['$skip']); revision_calls.append(skip)
            states = [('Active', '2026-10-01'), ('Released', '2026-10-02'), ('New', '2026-10-03'), ('Active', '2026-10-30'), ('Released', '2026-11-02'), ('Active', '2026-11-09')]
            rows = [{'rev': i + 1, 'fields': {**item(1, state)['fields'], 'System.ChangedDate': date + 'T00:00:00Z'}} for i, (state, date) in enumerate(states)]
            return httpx.Response(200, json={'value': rows[skip:skip + 2]})
        raise AssertionError(request.url.path)
    batch = asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(context()))
    ticket = batch.tickets[0]
    assert ticket.started_at.isoformat().startswith('2026-10-30')
    assert ticket.closed_at.isoformat().startswith('2026-11-02')
    assert revision_calls == [0, 2, 4, 6]
    metrics = aggregate([('ado', batch)], '2026-11-06', 'UTC')['metrics']
    assert metrics['closed'] == 1 and metrics['cycle'] == 3


def test_empty_success_has_real_zero_for_connected_workstream():
    def handler(request):
        data = metadata(request)
        return httpx.Response(200, json=data if data is not None else {'workItems': []})
    batch = asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(context()))
    result = aggregate([('ado', batch)], '2026-11-06', 'UTC')
    assert result['workstreamMetrics'] == {'df': {'open': 0, 'closed': 0}}
    assert result['metrics']['closed'] == 0 and result['metrics']['regression'] is None


def test_missing_batch_or_failed_project_never_returns_complete_snapshot():
    def handler(request):
        data = metadata(request)
        if data is not None: return httpx.Response(200, json=data)
        if request.url.path.endswith('/wiql'): return httpx.Response(200, json={'workItems': [{'id': 1}]})
        return httpx.Response(200, json={'value': []})
    with pytest.raises(ConnectorUnavailable, match='omitted'):
        asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(context()))
    def denied(request): return httpx.Response(401, text='private-df')
    with pytest.raises(ConnectorUnavailable) as error:
        asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(denied)).pull(context(('df', 'mb'))))
    assert 'private' not in str(error.value)


def test_scope_cannot_redirect_pat_to_another_host():
    from dataclasses import replace
    ctx = replace(context(), scope=json.dumps({'df': {**PROJECTS['df'], 'organization': 'attacker'}}))
    def handler(request): raise AssertionError('No request should be made')
    with pytest.raises(ConnectorUnavailable):
        asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(ctx))


def test_throttle_retry_keeps_query_parameters(monkeypatch):
    calls = []
    async def no_sleep(seconds): pass
    monkeypatch.setattr(asyncio, 'sleep', no_sleep)
    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={'Retry-After': '0'}) if len(calls) == 1 else httpx.Response(200, json={'workItems': []})
    async def request():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await AzureDevOpsConnector().request(client, 'POST', 'https://dev.azure.com/sgsintl/SGSCO.Dragonfly/_apis/wit/wiql', 'private', params={'$top': 2}, json={'query': 'query'})
    asyncio.run(request())
    assert len(calls) == 2
    assert all(call.url.params['$top'] == '2' for call in calls)


def test_retired_historical_state_does_not_invent_cycle_start():
    def handler(request):
        data = metadata(request)
        if data is not None: return httpx.Response(200, json=data)
        if request.url.path.endswith('/wiql'):
            ids = [] if '[System.Id] > 1 ' in json.loads(request.content)['query'] else [{'id': 1}]
            return httpx.Response(200, json={'workItems': ids})
        if request.url.path.endswith('/workitemsbatch'):
            return httpx.Response(200, json={'value': [item(1, 'Released')]})
        if request.url.path.endswith('/revisions'):
            rows = [] if request.url.params['$skip'] != '0' else [
                {'rev': 1, 'fields': item(1, 'Retired Drafting')['fields']},
                {'rev': 2, 'fields': item(1, 'Released')['fields']}]
            return httpx.Response(200, json={'value': rows})
        raise AssertionError(request.url.path)
    batch = asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(context()))
    assert batch.tickets[0].started_at is None
    assert batch.tickets[0].closed_at is not None
    assert batch.warnings and aggregate([('ado', batch)], '2026-11-06', 'UTC')['metrics']['cycle'] is None


def test_unknown_current_state_is_preserved_and_flagged():
    def handler(request):
        data = metadata(request)
        if data is not None: return httpx.Response(200, json=data)
        if request.url.path.endswith('/wiql'):
            ids = [] if '[System.Id] > 1 ' in json.loads(request.content)['query'] else [{'id': 1}]
            return httpx.Response(200, json={'workItems': ids})
        return httpx.Response(200, json={'value': [item(1, 'Legacy Drafting')]})
    batch = asyncio.run(AzureDevOpsConnector(transport=httpx.MockTransport(handler)).pull(context()))
    assert batch.tickets[0].state == 'unknown'
    assert batch.tickets[0].source_state == 'Legacy Drafting'
    assert 'retired workflow' in batch.warnings[0]
