import json
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.models import AzureAccount, SourceConnection, User
from app.security import passwords
from app.services.azure_accounts import personal_source
from app.security import decrypt

TOKEN = 'test-private-token-not-a-real-pat'


def test_azure_tokens_are_private_encrypted_and_removable(signed_in, application):
    assert signed_in.put('/api/azure/df', json={'token': TOKEN}).status_code == 200
    response = signed_in.get('/api/azure')
    assert TOKEN not in response.text
    assert next(item for item in response.json() if item['id'] == 'df')['connected']
    with application.state.db() as db:
        saved = db.scalar(select(AzureAccount))
        assert TOKEN not in saved.credential_cipher
        original_user = saved.user_id
        other = User(email='other@example.com', name='Other', password_hash=passwords.hash('Another-password-123!'))
        db.add(other)
        db.commit()
        other_id = other.id
        source = db.get(SourceConnection, 'ado')
        source.enabled = True
        source.credential_cipher = saved.credential_cipher
        db.commit()
        # A global PAT must never be used for another signed-in user.
        assert not personal_source(db, source, other_id, application.state.settings).enabled
        own = personal_source(db, source, original_user, application.state.settings)
        assert json.loads(decrypt(application.state.settings, own.credential_cipher)) == {'df': TOKEN}
    with TestClient(application) as other_client:
        login = other_client.post('/api/auth/login', json={'email': 'other@example.com', 'password': 'Another-password-123!'})
        other_client.headers['x-csrf-token'] = login.json()['csrfToken']
        assert not any(item['connected'] for item in other_client.get('/api/azure').json())
        assert other_client.post('/api/azure/df/check').status_code == 400
        assert other_client.delete('/api/azure/df').status_code == 200
    assert next(item for item in signed_in.get('/api/azure').json() if item['id'] == 'df')['connected']
    assert signed_in.delete('/api/azure/df').status_code == 200
    assert not any(item['connected'] for item in signed_in.get('/api/azure').json())


def test_azure_auth_validation_and_no_global_configuration(client, signed_in):
    assert signed_in.put('/api/azure/mb', json={'token': 'short'}).status_code == 422
    assert signed_in.put('/api/azure/unknown', json={'token': TOKEN}).status_code == 404
    response = signed_in.put('/api/azure/mb', json={'token': TOKEN}, headers={'x-csrf-token': 'wrong'})
    assert response.status_code == 403
    assert signed_in.put('/api/sources/ado', json={'version': 1, 'url': 'https://dev.azure.com', 'scope': 'project', 'authType': 'pat'}).status_code == 400


def test_azure_check_uses_owners_token_and_does_not_import(signed_in, application):
    calls = []
    import httpx
    from app.connectors.azure import AzureDevOpsConnector

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={'value': [{'name': 'Bug'}]})

    application.state.connectors.register('ado', AzureDevOpsConnector(transport=httpx.MockTransport(respond)))
    signed_in.put('/api/azure/mb', json={'token': TOKEN})
    assert calls == []
    result = signed_in.post('/api/azure/mb/check')
    assert result.json()['status'] == 'healthy'
    assert calls[0].headers['authorization'] == httpx.BasicAuth('', TOKEN)._auth_header
    assert calls[0].url.params['api-version'] == '7.1'
    assert 'sgsco-cft/Mediabox' in str(calls[0].url)
    signed_in.get('/api/azure')
    assert len(calls) == 1
    with application.state.db() as db:
        from app.models import SourceSnapshot
        assert list(db.scalars(select(SourceSnapshot))) == []


def test_pull_uses_personal_credentials_and_rejects_rotation(signed_in, application):
    from test_backend import CountingConnector, PERIOD
    class RotatingConnector(CountingConnector):
        async def pull(self, context):
            assert context.auth_type == 'personal_pat'
            assert json.loads(context.credential) == {'df': TOKEN}
            assert json.loads(context.scope)['df']['organization'] == 'sgsintl'
            with application.state.db() as db:
                row = db.scalar(select(AzureAccount))
                row.version += 1
                db.commit()
            return await super().pull(context)
    connector = RotatingConnector()
    application.state.connectors.register('ado', connector)
    signed_in.put('/api/azure/df', json={'token': TOKEN})
    result = signed_in.post('/api/pulls', json={'period': PERIOD, 'sources': ['ado']})
    assert result.status_code == 200
    assert connector.calls == 1
    assert result.json()['run']['status'] == 'failed'
    assert 'changed' in result.json()['run']['results'][0]['error']
    assert TOKEN not in result.text


def test_azure_requires_session_and_failed_access_is_sanitized(client, signed_in, application, monkeypatch):
    import httpx
    with TestClient(application) as anonymous:
        assert anonymous.get('/api/azure').status_code == 401
        assert anonymous.put('/api/azure/df', json={'token': TOKEN}).status_code == 401
    async def failed(self, url, **kwargs):
        raise httpx.ConnectError(TOKEN)
    monkeypatch.setattr(httpx.AsyncClient, 'get', failed)
    signed_in.put('/api/azure/df', json={'token': TOKEN})
    result = signed_in.post('/api/azure/df/check')
    assert result.json()['status'] == 'unreachable'
    assert TOKEN not in result.text


def test_pull_preserves_unconnected_project_and_marks_it_stale(signed_in, application):
    from app.schemas import PullBatch, Ticket
    from datetime import datetime, timezone
    from test_backend import PERIOD
    class ScopedConnector:
        async def pull(self, context):
            keys = list(json.loads(context.credential))
            return PullBatch(complete=True, capabilities=['tickets'], covered_workstreams=keys, tickets=[Ticket(external_id=key + ':1', workstream_id=key, state='open', created_at=datetime(2026, 10, 1, tzinfo=timezone.utc)) for key in keys])
    application.state.connectors.register('ado', ScopedConnector())
    for key in ['df', 'mb']:
        signed_in.put('/api/azure/' + key, json={'token': TOKEN})
    result = signed_in.post('/api/pulls', json={'period': PERIOD, 'sources': ['ado']})
    assert result.json()['run']['status'] == 'succeeded'
    signed_in.delete('/api/azure/mb')
    result = signed_in.post('/api/pulls', json={'period': PERIOD, 'sources': ['ado']})
    assert result.json()['run']['status'] == 'succeeded'
    counts = {row['id']: row['open'] for row in result.json()['workspace']['workstreams']}
    assert counts['df'] == 1 and counts['mb'] == 1
    assert result.json()['workspace']['freshness'][0]['status'] == 'stale'
    status = signed_in.get('/api/status', params={'period': PERIOD}).json()
    azure = next(source for source in status['sources'] if source['id'] == 'ado')
    assert any('stale' in warning for warning in azure['warnings'])
