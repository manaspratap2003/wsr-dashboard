import asyncio
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from app.connectors.base import HealthResult
from app.maintenance import cleanup_candidates
from app.models import PullRun, SavedReport, SourceConnection, User
from test_backend import CountingConnector, PERIOD, configure


def test_status_reads_never_check_or_pull_provider_data(signed_in, application):
    class HealthConnector(CountingConnector):
        health_calls = 0
        async def health(self, context):
            self.health_calls += 1
            return HealthResult(status='healthy')
    connector = HealthConnector()
    application.state.connectors.register('ado', connector)
    configure(signed_in)
    for _ in range(3):
        state = signed_in.get('/api/status', params={'period': PERIOD}).json()
        assert state['database']['status'] == 'healthy'
    assert connector.calls == 0
    assert connector.health_calls == 0
    response = signed_in.post('/api/status/check', params={'period': PERIOD})
    assert response.status_code == 200
    ado = next(source for source in response.json()['sources'] if source['id'] == 'ado')
    assert ado['health']['status'] == 'healthy'
    assert connector.health_calls in (1, 2)
    assert connector.calls == 0
    with application.state.db() as db:
        from app.models import AzureAccount
        for row in db.scalars(select(AzureAccount)):
            row.checked_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        source = db.get(SourceConnection, 'ado')
        source.health_checked_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        db.commit()
    state = signed_in.get('/api/status', params={'period': PERIOD}).json()
    assert next(source for source in state['sources'] if source['id'] == 'ado')['health']['status'] == 'unknown'


def test_not_configured_and_not_integrated_are_honest_states(signed_in):
    state = signed_in.get('/api/status', params={'period': PERIOD}).json()
    assert all(source['health']['status'] == 'not_configured' for source in state['sources'])
    configure(signed_in)
    state = signed_in.get('/api/status', params={'period': PERIOD}).json()
    ado = next(source for source in state['sources'] if source['id'] == 'ado')
    assert ado['health']['status'] in ('not_integrated', 'not_configured', 'unknown')
    assert ado['lastSavedAt'] is None
    assert ado['recordCount'] is None


def test_source_progress_is_visible_before_pull_finishes(signed_in, application):
    started, release = threading.Event(), threading.Event()
    class ProgressConnector(CountingConnector):
        async def pull(self, context):
            await context.report_progress(125)
            started.set()
            await asyncio.to_thread(release.wait, 10)
            return await super().pull(context)
    application.state.connectors.register('ado', ProgressConnector(125))
    configure(signed_in)
    with ThreadPoolExecutor() as pool:
        future = pool.submit(signed_in.post, '/api/pulls', json={'period': PERIOD})
        assert started.wait(5)
        state = signed_in.get('/api/status', params={'period': PERIOD}).json()
        assert state['activeRun']['status'] == 'running'
        assert state['activeRun']['phase'] == 'fetching'
        assert state['activeRun']['results'][0]['records'] == 125
        assert state['activeRun']['results'][0]['status'] == 'fetching'
        release.set()
        result = future.result(timeout=10)
    assert result.json()['run']['status'] == 'succeeded'
    assert result.json()['run']['phase'] == 'completed'
    state = signed_in.get('/api/status', params={'period': PERIOD}).json()
    assert state['activeRun'] is None
    assert next(source for source in state['sources'] if source['id'] == 'ado')['recordCount'] == 125


def test_cleanup_preserves_ready_reports_and_recovers_expired_runs(signed_in, application):
    settings = application.state.settings
    settings.storage_path.mkdir()
    old = time.time() - 40 * 86400
    with application.state.db() as db:
        user = db.scalar(select(User))
        report = SavedReport(user_id=user.id, title='Preserved', period=PERIOD, created_at=datetime.now(timezone.utc).isoformat(), status='ready', snapshot={}, selection=[0])
        db.add(report)
        db.flush()
        protected = settings.storage_path / f'{report.id}.pptx'
        protected.write_bytes(b'protected')
        orphan = settings.storage_path / 'orphan.pptx'
        orphan.write_bytes(b'orphan')
        notes = settings.storage_path / 'notes.txt'
        notes.write_text('unrelated')
        for path in [protected, orphan, notes]:
            os.utime(path, (old, old))
        db.add(PullRun(user_id=user.id, period=PERIOD, active_key='workspace', status='running', started_at=time.time() - 1000))
        db.commit()
        assert cleanup_candidates(db, settings.storage_path, 30) == [orphan]
