"""A provisioned user follows public endpoints with the production Azure adapter."""
import io
import json
import zipfile

import httpx
from app.models import User
from app.security import passwords
from app.connectors.azure import AzureDevOpsConnector


def test_normal_user_signin_personal_pats_selected_week_pull_and_ppt(client, application):
    with application.state.db() as db:
        db.add(User(email='normal.user@example.com', name='Normal User', password_hash=passwords.hash('Normal-user-test-123!')))
        db.commit()
    upstream = []
    def provider(request):
        upstream.append(request.url.path)
        df = '/sgsintl/' in request.url.path
        key = 'df' if df else 'mb'
        assert request.headers['authorization'] == httpx.BasicAuth('', 'normal-private-token-' + key)._auth_header
        if request.url.path.endswith('/workitemtypes'):
            return httpx.Response(200, json={'value': [{'name': 'Bug'}]})
        if request.url.path.endswith('/states'):
            return httpx.Response(200, json={'value': [{'name': 'Closed', 'category': 'Completed'}]})
        body = json.loads(request.content)
        if request.url.path.endswith('/wiql'):
            previous = '2026-10-30T18:29' in body['query']
            count = 1 if previous else 2 if df else 3
            base = 100 if df else 200
            if previous: base += 1000
            ids = list(range(base, base + count)) if '[System.Id] > 0 ' in body['query'] else []
            return httpx.Response(200, json={'workItems': [{'id': identity} for identity in ids]})
        if request.url.path.endswith('/workitemsbatch'):
            previous = body['ids'][0] >= 1000
            assert ('2026-10-30T18:29' in body['asOf']) == previous
            created = '2026-10-26' if previous else '2026-11-01'
            started = '2026-10-27' if previous else '2026-11-02'
            closed = '2026-10-28' if previous else '2026-11-03'
            records = [{'id': identity, 'fields': {
                'System.Title': 'Normal user delivery item', 'System.TeamProject': 'SGSCO.Dragonfly' if df else 'Mediabox',
                'System.WorkItemType': 'Bug', 'System.State': 'Closed',
                'System.CreatedDate': created + 'T00:00:00Z', 'System.ChangedDate': closed + 'T00:00:00Z',
                'Microsoft.VSTS.Common.ActivatedDate': started + 'T00:00:00Z',
                'Microsoft.VSTS.Common.ClosedDate': closed + 'T00:00:00Z'}} for identity in body['ids']]
            return httpx.Response(200, json={'value': records})
        raise AssertionError(request.url.path)
    application.state.connectors.register('ado', AzureDevOpsConnector(transport=httpx.MockTransport(provider)))
    assert client.get('/api/workspace').status_code == 401
    login = client.post('/api/auth/login', json={'email': 'normal.user@example.com', 'password': 'Normal-user-test-123!'})
    assert login.status_code == 200
    client.headers['X-CSRF-Token'] = login.json()['csrfToken']
    assert not any(row['connected'] for row in client.get('/api/azure').json())
    for key in ['df', 'mb']:
        response = client.put('/api/azure/' + key, json={'token': 'normal-private-token-' + key})
        assert response.status_code == 200
        assert 'normal-private-token' not in response.text
        assert client.post('/api/azure/' + key + '/check').json()['status'] == 'healthy'
    assert len(upstream) == 2
    assert all(path.endswith('/workitemtypes') for path in upstream)
    for period, expected in [('2026-11-06', (2, 3)), ('2026-10-30', (1, 1))]:
        result = client.post('/api/pulls', json={'period': period})
        assert result.status_code == 200 and result.json()['run']['status'] == 'succeeded'
        workspace = client.get('/api/workspace', params={'period': period}).json()
        assert workspace['metrics']['closed'] == sum(expected)
        assert tuple(project['metrics']['closed'] for project in workspace['projectReports']) == expected
        before_export = len(upstream)
        response = client.post('/api/reports', json={'period': period, 'title': 'Normal user weekly report', 'selection': list(range(18))})
        assert response.status_code == 201
        snapshot = client.get('/api/reports/' + response.json()['id'] + '/snapshot').json()
        assert snapshot['workspace']['period'] == period
        download = client.get('/api/reports/' + response.json()['id'] + '/download')
        assert download.status_code == 200
        with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
            assert f'>{sum(expected)}<' in archive.read('ppt/slides/slide2.xml').decode()
            assert 'Dragonfly' in archive.read('ppt/slides/slide5.xml').decode()
            assert 'Mediabox' in archive.read('ppt/slides/slide8.xml').decode()
            assert f'>{expected[0]}<' in archive.read('ppt/slides/slide5.xml').decode()
            assert f'>{expected[1]}<' in archive.read('ppt/slides/slide8.xml').decode()
        assert len(upstream) == before_export
    # Changing the selected week must leave the first week's saved data intact.
    assert client.get('/api/workspace', params={'period': '2026-11-06'}).json()['metrics']['closed'] == 5
    assert client.post('/api/auth/logout').status_code == 200
    assert client.get('/api/azure').status_code == 401
