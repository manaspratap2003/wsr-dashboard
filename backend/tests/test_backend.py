import asyncio
import hashlib
import io
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from sqlalchemy import select
from app.models import SourceConnection, SourceSnapshot
from app.schemas import PullBatch, Ticket

PERIOD = '2026-11-06'


def configure(client, source='ado'):
    response = client.put('/api/azure/df', json={'token': 'connector-test-secret'})
    assert response.status_code == 200
    response_mb = client.put('/api/azure/mb', json={'token': 'connector-test-secret'})
    assert response_mb.status_code == 200
    return response


class CountingConnector:
    def __init__(self, count=1):
        self.calls, self.count, self.contexts = 0, count, []
    async def pull(self, context):
        self.calls += 1
        self.contexts.append(context)
        return PullBatch(complete=True, capabilities=['tickets'], covered_workstreams=['mb', 'df'], tickets=[Ticket(external_id=f"ado:{i}", workstream_id='mb', state='completed', created_at=datetime(2026, 11, 1, tzinfo=timezone.utc), started_at=datetime(2026, 11, 2, tzinfo=timezone.utc), closed_at=datetime(2026, 11, 4, tzinfo=timezone.utc)) for i in range(self.count + self.calls - 1)])


class FailingConnector:
    async def pull(self, context):
        raise RuntimeError('SECRET must never appear in an API error')


def test_authentication_csrf_and_logout(client):
    assert client.get('/api/workspace').status_code == 401
    assert client.post('/api/auth/login', json={'email': 'tester@example.com', 'password': 'wrong'}).status_code == 401
    assert client.post('/api/auth/login', headers={'origin': 'https://untrusted.example'}, json={'email': 'tester@example.com', 'password': 'Test-only-password-123!'}).status_code == 403
    for seeded_email in ('manaspratap.singh@5flowtech.com', 'Retheesh.Kumar@5flowtech.com'):
        login = client.post('/api/auth/login', json={'email': seeded_email, 'password': 'Test-only-seed-password!'})
        assert login.status_code == 200
        assert client.post('/api/auth/logout', headers={'x-csrf-token': login.json()['csrfToken']}).status_code == 200


def test_unconfigured_sso_cannot_create_session(client):
    assert client.get('/api/auth/config').json()['ssoEnabled'] is False
    assert client.get('/api/auth/sso/login').status_code == 503
    assert client.get('/api/auth/me').status_code == 401


def test_encrypted_secrets_and_versioned_configuration(signed_in, application):
    response = configure(signed_in)
    assert 'connector-test-secret' not in response.text
    state = signed_in.get('/api/workspace').json()
    source = next(item for item in state['sources'] if item['id'] == 'ado')
    assert source['hasCredentials'] is True
    with application.state.db() as db:
        record = db.get(SourceConnection, 'ado')
        assert record is not None


def test_weekly_drafts_and_conflict_protection(signed_in):
    state = signed_in.get('/api/workspace', params={'period': PERIOD}).json()
    body = {'notes': 'Saved weekly commentary', 'focus': 'Next action', 'resolved': ['cycle'], 'version': state['version']}
    assert signed_in.patch(f'/api/periods/{PERIOD}/draft', json=body).status_code == 200
    assert signed_in.patch(f'/api/periods/{PERIOD}/draft', json={**body, 'notes': 'stale edit'}).status_code == 409
    assert signed_in.get('/api/workspace', params={'period': PERIOD}).json()['notes'] == body['notes']
    assert signed_in.get('/api/workspace', params={'period': '2026-10-30'}).json()['notes'] != body['notes']
    assert signed_in.post('/api/periods/2026-11-13').json()['dataKind'] == 'empty'


def test_workstream_crud(signed_in):
    body = {'name': 'New Stream', 'owner': 'Test Owner', 'description': 'Delivery', 'source': 'Azure DevOps', 'health': 'On track', 'progress': 20, 'color': 'blue'}
    created = signed_in.post('/api/workstreams', json=body)
    assert created.status_code == 201
    identity = created.json()
    assert signed_in.put('/api/workstreams/' + identity['id'], json={**body, 'progress': 70, 'version': identity['version']}).status_code == 200
    assert signed_in.put('/api/workstreams/' + identity['id'], json={**body, 'version': 1}).status_code == 409
    assert signed_in.delete('/api/workstreams/' + identity['id']).status_code == 200


def test_explicit_fresh_pull_and_full_dataset(signed_in, application):
    connector = CountingConnector(450)
    application.state.connectors.register('ado', connector)
    configure(signed_in)
    for _ in range(3):
        signed_in.get('/api/workspace')
        signed_in.get('/api/pulls')
        signed_in.get('/api/reports')
    assert connector.calls == 0
    first = signed_in.post('/api/pulls', json={'period': PERIOD})
    assert first.status_code == 200
    assert first.json()['run']['status'] == 'succeeded'
    assert first.json()['workspace']['metrics']['closed'] == 450
    second = signed_in.post('/api/pulls', json={'period': PERIOD})
    assert second.json()['workspace']['metrics']['closed'] == 451
    assert connector.calls == 2
    with application.state.db() as db:
        assert len(list(db.scalars(select(SourceSnapshot)))) == 1


def test_missing_adapter_preserves_previous_data(signed_in, application):
    configure(signed_in)
    application.state.connectors._adapters.pop('ado', None)
    before = signed_in.get('/api/workspace', params={'period': PERIOD}).json()
    result = signed_in.post('/api/pulls', json={'period': PERIOD}).json()
    assert result['run']['status'] == 'failed'
    assert 'not integrated' in result['run']['results'][0]['error']
    assert result['workspace']['metrics'] == before['metrics']
    assert result['workspace']['dataKind'] == 'sample'


def test_incomplete_batch_is_rejected(signed_in, application):
    class BadConnector:
        async def pull(self, context):
            return {'complete': False, 'capabilities': ['tickets'], 'tickets': []}
    application.state.connectors.register('ado', BadConnector())
    configure(signed_in)
    assert signed_in.post('/api/pulls', json={'period': PERIOD}).json()['run']['status'] == 'failed'


def test_concurrent_pulls_and_configuration_change(signed_in, application):
    started, release = threading.Event(), threading.Event()
    class SlowConnector(CountingConnector):
        async def pull(self, context):
            started.set()
            await asyncio.to_thread(release.wait, 10)
            return await super().pull(context)
    application.state.connectors.register('ado', SlowConnector())
    configure(signed_in)
    with ThreadPoolExecutor() as pool:
        future = pool.submit(signed_in.post, '/api/pulls', json={'period': PERIOD})
        assert started.wait(5)
        assert signed_in.post('/api/pulls', json={'period': PERIOD}).status_code == 409
        signed_in.delete('/api/azure/df')
        release.set()
        response = future.result(timeout=10)
    assert response.status_code == 200


def test_immutable_editable_report_and_protected_download(signed_in):
    slide_count = len(signed_in.get('/api/workspace', params={'period': PERIOD}).json()['slides'])
    response = signed_in.post('/api/reports', json={'period': PERIOD, 'title': 'Test Weekly Report', 'selection': list(range(slide_count))})
    assert response.status_code == 201, response.text
    report = response.json()
    path = f"/api/reports/{report['id']}"
    downloaded = signed_in.get(path + '/download')
    assert downloaded.status_code == 200
    with zipfile.ZipFile(io.BytesIO(downloaded.content)) as archive:
        assert len([name for name in archive.namelist() if name.startswith('ppt/slides/slide') and name.endswith('.xml')]) == slide_count
    original = signed_in.get(path + '/snapshot').json()
    state = signed_in.get('/api/workspace', params={'period': PERIOD}).json()
    signed_in.patch(f'/api/periods/{PERIOD}/draft', json={'notes': 'Different later notes', 'focus': '', 'resolved': [], 'version': state['version']})
    assert signed_in.get(path + '/snapshot').json() == original
    assert hashlib.sha256(signed_in.get(path + '/download').content).digest() == hashlib.sha256(downloaded.content).digest()
    signed_in.post('/api/auth/logout')
    assert signed_in.get(path + '/download').status_code == 401


def test_deleted_initial_workstreams_are_not_reseeded(signed_in, application):
    from app.security import passwords
    from app.services.workspace import bootstrap
    assert signed_in.delete('/api/workstreams/df').status_code == 200
    with application.state.db() as db:
        bootstrap(db, application.state.settings, passwords.hash)
    state = signed_in.get('/api/workspace').json()
    assert 'df' not in {stream['id'] for stream in state['workstreams']}


def test_pull_history_is_scoped_to_the_signed_in_user(client, application):
    login = client.post('/api/auth/login', json={'email': 'tester@example.com', 'password': 'Test-only-password-123!'})
    client.headers['x-csrf-token'] = login.json()['csrfToken']
    configure(client)
    application.state.connectors.register('ado', CountingConnector())
    pull = client.post('/api/pulls', json={'period': PERIOD})
    assert pull.status_code == 200
    run_id = pull.json()['run']['id']
    assert client.get(f'/api/pulls/{run_id}').status_code == 200
    assert client.get('/api/pulls').json()[0]['id'] == run_id

    second_login = client.post('/api/auth/login', json={
        'email': 'Retheesh.Kumar@5flowtech.com', 'password': 'Test-only-seed-password!',
    })
    assert second_login.status_code == 200
    assert client.get(f'/api/pulls/{run_id}').status_code == 404
    assert client.get('/api/pulls').json() == []
    assert client.get('/api/status', params={'period': PERIOD}).json()['runs'] == []
