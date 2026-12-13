import asyncio
import json
from datetime import datetime, timezone
from time import perf_counter

from sqlalchemy import select, text

from ..connectors.base import PullContext
from ..models import PullRun, SourceConnection, SourceSnapshot, Workstream
from ..security import decrypt
from ..maintenance import recover_stale_operations
from .metrics import window
from .azure_accounts import personal_source, accounts
from .pulls import run_payload


def connection_context(source, period, settings, stream_ids):
    start, end = window(period, settings.report_timezone)
    return PullContext(source_id=source.id, base_url=source.url, scope=source.scope, auth_type=source.auth_type, username=source.username, credential=decrypt(settings, source.credential_cipher), period=period, window_start=start, window_end=end, workstream_ids=stream_ids)


def status_payload(db, period, app, user_id=None):
    recover_stale_operations(db, app.state.settings)
    started = perf_counter()
    db.execute(text('SELECT 1'))
    latency = round((perf_counter() - started) * 1000, 1)
    source_states = []
    for source in db.scalars(select(SourceConnection).order_by(SourceConnection.id)):
        if source.id == 'ado':
            source = personal_source(db, source, user_id, app.state.settings)
            source.last_error = None
            owned = accounts(db, user_id)
            source.health_status = 'healthy' if owned and all(row.health_status == 'healthy' for row in owned) else 'unreachable' if any(row.health_status == 'unreachable' for row in owned) else 'unknown'
            checked = [row.checked_at for row in owned if row.checked_at]
            source.health_checked_at = min(checked) if len(checked) == len(owned) and checked else None
            source.health_message = 'Your saved Azure projects passed their access checks.' if source.health_status == 'healthy' else 'Open Manage PATs to check access for each saved project.'
        snapshot = db.scalar(select(SourceSnapshot).where(SourceSnapshot.source_id == source.id, SourceSnapshot.period == period))
        if not source.enabled:
            health = {'status': 'not_configured', 'message': 'Waiting for source configuration.'}
        elif not app.state.connectors.ready(source.id):
            health = {'status': 'not_integrated', 'message': 'Source is configured. Its API adapter is awaiting integration.'}
        else:
            health = {'status': source.health_status, 'message': source.health_message or 'Run a health check to verify this API.'}
        if source.health_checked_at and health['status'] == 'healthy' and (datetime.now(timezone.utc) - datetime.fromisoformat(source.health_checked_at)).total_seconds() > app.state.settings.health_max_age_seconds:
            health = {'status': 'unknown', 'message': 'The last health check expired. Check this API again.'}
        health.update({'checkedAt': source.health_checked_at, 'latencyMs': source.health_latency_ms})
        source_states.append({'id': source.id, 'name': source.name, 'description': source.description, 'color': source.color, 'initials': source.initials, 'configured': source.enabled, 'adapterReady': app.state.connectors.ready(source.id), 'url': source.url, 'scope': ', '.join(item['project'] for item in json.loads(source.scope).values()) if source.id == 'ado' else source.scope, 'health': health, 'warnings': snapshot.payload.get('warnings', []) if snapshot else [], 'lastSavedAt': snapshot.pulled_at if snapshot else None, 'recordCount': len(snapshot.payload.get('tickets', [])) + len(snapshot.payload.get('effort', [])) if snapshot else None, 'lastError': source.last_error, 'scopeChanged': bool(snapshot and snapshot.source_version != source.version)})
    runs = list(db.scalars(select(PullRun).where(PullRun.period == period, PullRun.user_id == user_id).order_by(PullRun.started_at.desc()).limit(15)))
    active = db.scalar(select(PullRun).where(PullRun.active_key == 'workspace'))
    return {'checkedAt': datetime.now(timezone.utc).isoformat(), 'period': period, 'api': {'status': 'healthy'}, 'database': {'status': 'healthy', 'latencyMs': latency}, 'sources': source_states, 'runs': [run_payload(run) for run in runs], 'activeRun': run_payload(active) if active and active.user_id == user_id else None}


async def check_sources(app, period, user_id=None):
    settings = app.state.settings
    with app.state.db() as db:
        sources = list(db.scalars(select(SourceConnection).where(SourceConnection.enabled.is_(True))))
        identities = tuple(db.scalars(select(Workstream.id)))
        contexts = [(source.id, source.version, connection_context(source, period, settings, identities)) for source in sources if source.id != 'ado' and app.state.connectors.ready(source.id)]

    async def check(identity, version, context):
        started = perf_counter()
        try:
            async with asyncio.timeout(10):
                result = await app.state.connectors.health(context)
                status = result.status
        except Exception:
            status = 'unreachable'
        elapsed = round((perf_counter() - started) * 1000, 1)
        with app.state.db() as db:
            source = db.scalar(select(SourceConnection).where(SourceConnection.id == identity).with_for_update())
            if source.version != version or not source.enabled:
                return
            source.health_status = status
            source.health_checked_at = datetime.now(timezone.utc).isoformat()
            source.health_latency_ms = elapsed
            source.health_message = {'healthy': 'API responded successfully.', 'degraded': 'API responded with a degraded health status.', 'unreachable': 'The API health check failed or timed out.', 'unknown': 'The adapter does not provide a health check yet.'}[status]
            db.commit()

    from .azure_accounts import check_account
    if user_id:
        with app.state.db() as db:
            keys = [row.workstream_id for row in accounts(db, user_id)]
        for key in keys:
            with app.state.db() as db:
                await check_account(app, user_id, key, db)
    await asyncio.gather(*(check(*context) for context in contexts))
    with app.state.db() as db:
        return status_payload(db, period, app, user_id)
