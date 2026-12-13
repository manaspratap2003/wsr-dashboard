import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from dataclasses import replace

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from ..connectors.base import ConnectorUnavailable, PullContext
from ..models import PullRun, ReportPeriod, SourceConnection, SourceSnapshot, Workstream
from ..schemas import PullBatch
from ..security import decrypt
from .metrics import aggregate, window
from .azure_accounts import personal_source, accounts
from .workspace import get_period, workspace_payload

logger = logging.getLogger(__name__)


def run_payload(run):
    return {'id': run.id, 'period': run.period, 'status': run.status, 'phase': run.phase, 'startedAt': datetime.fromtimestamp(run.started_at, timezone.utc).isoformat(), 'finishedAt': datetime.fromtimestamp(run.finished_at, timezone.utc).isoformat() if run.finished_at else None, 'results': run.results}


async def pull_now(app, user_id, body):
    settings = app.state.settings
    period = body.period.isoformat()
    start, end = window(period, settings.report_timezone)
    with app.state.db() as db:
        get_period(db, period)
        db.execute(update(PullRun).where(PullRun.active_key == 'workspace', PullRun.started_at < time.time() - settings.pull_timeout_seconds - 30).values(active_key=None, status='failed', finished_at=time.time(), phase='failed', results=[{'error': 'Previous pull was interrupted. Start a new pull.'}]))
        query = select(SourceConnection).order_by(SourceConnection.id)
        if body.sources:
            query = query.where(SourceConnection.id.in_(body.sources))
        sources = [personal_source(db, source, user_id, settings) for source in db.scalars(query)]
        sources = [source for source in sources if source.enabled]
        azure_versions = {row.id: row.version for row in accounts(db, user_id)}
        if not sources or (body.sources and len(sources) != len(set(body.sources))):
            raise HTTPException(400, 'Connect Azure DevOps (Dragonfly / Mediabox) and save your Personal Access Token (PAT) before pulling data.')
        run = PullRun(user_id=user_id, period=period, active_key='workspace', started_at=time.time(), phase='fetching', results=[{'source': source.id, 'status': 'queued', 'records': 0} for source in sources])
        db.add(run)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, 'A data pull is already running. Wait for it to finish.')
        run_id = run.id
        stream_ids = tuple(db.scalars(select(Workstream.id)))
        contexts = [(source.version, PullContext(source_id=source.id, base_url=source.url, scope=source.scope, auth_type=source.auth_type, username=source.username, credential=decrypt(settings, source.credential_cipher), period=period, window_start=start - timedelta(days=35), window_end=end, workstream_ids=stream_ids)) for source in sources]

    def progress(source_id, status, records=0, error=None):
        with app.state.db() as db:
            record = db.scalar(select(PullRun).where(PullRun.id == run_id).with_for_update())
            if record.status != 'running':
                return
            record.results = [
                {'source': source_id, 'status': status, 'records': max(records, item.get('records', 0)), **({'error': error} if error else {})}
                if item.get('source') == source_id else item
                for item in record.results
            ]
            db.commit()

    async def fetch(version, context):
        async def report_progress(count):
            if not isinstance(count, int) or count < 0 or count > 200000:
                raise ValueError('Invalid progress count')
            progress(context.source_id, 'fetching', count)
        context = replace(context, report_progress=report_progress)
        progress(context.source_id, 'fetching')
        try:
            async with asyncio.timeout(settings.pull_timeout_seconds):
                batch = await app.state.connectors.pull(context)
                known_ids = set(context.workstream_ids)
                if any(identity not in known_ids for identity in [*batch.covered_workstreams, *batch.quality_by_workstream]):
                    raise ValueError('Unknown covered workstream ID')
                if any(record.workstream_id not in known_ids for record in [*batch.tickets, *batch.effort]):
                    raise ValueError('Unknown workstream ID')
                progress(context.source_id, 'fetched', len(batch.tickets) + len(batch.effort))
                return context.source_id, version, batch, None
        except ConnectorUnavailable as error:
            progress(context.source_id, 'failed', error=str(error))
            return context.source_id, version, None, str(error)
        except TimeoutError:
            progress(context.source_id, 'failed', error='Source request timed out.')
            return context.source_id, version, None, 'The source timed out. Existing saved data was retained.'
        except Exception:
            # Adapter exceptions can contain request URLs or credentials. Keep responses generic.
            logger.warning('Source pull failed for %s in run %s', context.source_id, run_id)
            progress(context.source_id, 'failed', error='The source request failed.')
            return context.source_id, version, None, 'The source pull failed validation or could not be completed. Check the adapter.'

    try:
        fetched = await asyncio.gather(*(fetch(version, context) for version, context in contexts))
        with app.state.db() as db:
            db.execute(update(PullRun).where(PullRun.id == run_id, PullRun.status == 'running').values(phase='saving'))
            db.commit()
        with app.state.db() as db:
            run = db.scalar(select(PullRun).where(PullRun.id == run_id).with_for_update())
            if run.status != 'running':
                raise HTTPException(409, 'This pull expired. Start a new pull.')
            results = []
            now = datetime.now(timezone.utc).isoformat()
            succeeded = 0
            for source_id, version, batch, error in fetched:
                source = db.scalar(select(SourceConnection).where(SourceConnection.id == source_id).with_for_update())
                if source.version != version or (source_id != 'ado' and not source.enabled) or (source_id == 'ado' and azure_versions != {row.id: row.version for row in accounts(db, user_id)}):
                    error = 'Source setup changed during this pull. Pull again with the new setup.'
                if error:
                    if source_id != 'ado':
                        source.last_error = error
                    results.append({'source': source_id, 'status': 'failed', 'error': error, 'records': 0})
                    continue
                snapshot = db.scalar(select(SourceSnapshot).where(SourceSnapshot.source_id == source_id, SourceSnapshot.period == period))
                if snapshot is None:
                    snapshot = SourceSnapshot(source_id=source_id, period=period)
                    db.add(snapshot)
                if source_id == 'ado' and snapshot.payload and batch.covered_workstreams:
                    previous = PullBatch.model_validate(snapshot.payload)
                    retained_ids = (set(previous.covered_workstreams) | set(previous.stale_workstreams) | {ticket.workstream_id for ticket in previous.tickets}) - set(batch.covered_workstreams)
                    if retained_ids:
                        batch = batch.model_copy(update={
                            'tickets': [*batch.tickets, *(ticket for ticket in previous.tickets if ticket.workstream_id in retained_ids)],
                            'stale_workstreams': sorted(retained_ids),
                            'quality_by_workstream': {
                                **{identity: value for identity, value in previous.quality_by_workstream.items() if identity in retained_ids},
                                **batch.quality_by_workstream,
                            },
                            'warnings': [*batch.warnings, 'Some Azure projects were not connected for this pull. Their previously saved records were retained and are stale.']})
                        batch = PullBatch.model_validate(batch.model_dump())
                snapshot.payload = batch.model_dump(mode='json')
                snapshot.source_version = version
                snapshot.run_id = run_id
                snapshot.pulled_at = now
                source.last_pull_at = now
                source.last_error = None
                succeeded += 1
                results.append({'source': source_id, 'status': 'succeeded', 'records': len(batch.tickets) + len(batch.effort)})
            db.flush()
            if succeeded:
                all_sources = list(db.scalars(select(SourceConnection).where((SourceConnection.enabled.is_(True)) | (SourceConnection.id == 'ado')).order_by(SourceConnection.id)))
                available = []
                freshness = []
                for source in all_sources:
                    snapshot = db.scalar(select(SourceSnapshot).where(SourceSnapshot.source_id == source.id, SourceSnapshot.period == period))
                    usable = snapshot and snapshot.source_version == source.version
                    if usable:
                        available.append((source.id, PullBatch.model_validate(snapshot.payload)))
                    freshness.append({'source': source.id, 'pulledAt': snapshot.pulled_at if usable else None, 'status': 'stale' if usable and snapshot.payload.get('stale_workstreams') else 'current' if usable and snapshot.run_id == run_id else 'stale' if usable else 'missing', 'error': source.last_error})
                snapshot_cutoffs = [batch.snapshot_cutoff for _, batch in available if batch.snapshot_cutoff]
                dataset = aggregate(available, period, settings.report_timezone, cutoff=min(snapshot_cutoffs, default=end))
                dataset['freshness'] = freshness
                record = db.scalar(select(ReportPeriod).where(ReportPeriod.period == period).with_for_update())
                # Draft edits and refreshes share this row. Retain draft metadata
                # from the latest committed edit while replacing source metrics.
                record.dataset = {
                    **dataset,
                    **{key: record.dataset[key] for key in ('speakerNotes', 'aiDraft', 'approvedTakeaways') if key in record.dataset},
                }
            run.results = results
            run.status = 'succeeded' if succeeded == len(fetched) else 'partial' if succeeded else 'failed'
            run.phase = 'completed' if succeeded else 'failed'
            run.active_key = None
            run.finished_at = time.time()
            db.commit()
            return {'run': run_payload(run), 'workspace': workspace_payload(db, period, settings, app.state.connectors, user_id)}
    except BaseException:
        with app.state.db() as db:
            run = db.get(PullRun, run_id)
            if run and run.status == 'running':
                run.status = 'failed'
                run.phase = 'failed'
                run.active_key = None
                run.finished_at = time.time()
                run.results = [{'error': 'Pull interrupted. Existing saved data was retained.'}]
                db.commit()
        raise
