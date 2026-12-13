from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import PullRun, ReportPeriod, SourceConnection, Workstream, new_id
from ..schemas import DraftInput, PullInput, SourceInput, WorkstreamInput
from ..security import SignedIn, encrypt, get_db, require_session
from ..services.pulls import pull_now, run_payload
from ..services.workspace import current_period, get_period, source_payload, workspace_payload, presentation_payload

router = APIRouter()
SignedInRequired = Depends(require_session)


@router.get('/workspace', tags=['Workspace'])
def workspace(request: Request, period: date | None = None, db: Session = Depends(get_db), auth: SignedIn = Depends(require_session)):
    selected = period.isoformat() if period else current_period(request.app.state.settings.report_timezone)
    return workspace_payload(db, selected, request.app.state.settings, request.app.state.connectors, auth.user.id)


@router.post('/periods/{period}', tags=['Workspace'])
def create_period(period: date, request: Request, db: Session = Depends(get_db), auth: SignedIn = Depends(require_session)):
    get_period(db, period.isoformat(), create=True)
    db.commit()
    return workspace_payload(db, period.isoformat(), request.app.state.settings, request.app.state.connectors, auth.user.id)


@router.patch('/periods/{period}/draft', tags=['Workspace'], dependencies=[SignedInRequired])
def save_draft(period: date, body: DraftInput, request: Request, db: Session = Depends(get_db)):
    record = db.scalar(select(ReportPeriod).where(ReportPeriod.period == period.isoformat()).with_for_update())
    if not record:
        raise HTTPException(404, 'Reporting period not found.')
    if record.version != body.version:
        raise HTTPException(409, 'This draft changed in another window. Reload before overwriting it.')
    record.notes = body.notes
    record.focus = body.focus
    record.resolved = body.resolved
    if body.speaker_notes is not None or 'ai_draft' in body.model_fields_set:
        updated_dataset = dict(record.dataset or {})
        if body.speaker_notes is not None:
            updated_dataset['speakerNotes'] = body.speaker_notes
        if 'ai_draft' in body.model_fields_set:
            if body.ai_draft is None:
                updated_dataset.pop('aiDraft', None)
            else:
                updated_dataset['aiDraft'] = body.ai_draft
        record.dataset = updated_dataset
    record.version += 1
    slides = presentation_payload(db, record, request.app.state.settings)['slides']
    version = record.version
    db.commit()
    return {'version': version, 'slides': slides}


@router.put('/sources/{source_id}', tags=['Sources'], dependencies=[SignedInRequired])
def configure_source(source_id: str, body: SourceInput, request: Request, db: Session = Depends(get_db)):
    if source_id == 'ado':
        raise HTTPException(400, 'Manage your personal Azure connections in the Azure section.')
    source = db.scalar(select(SourceConnection).where(SourceConnection.id == source_id).with_for_update())
    if not source:
        raise HTTPException(404, 'Source not found.')
    if source.version != body.version:
        raise HTTPException(409, 'This connection changed. Reload its configuration.')
    source.url = body.url
    source.scope = body.scope
    source.auth_type = body.authType
    source.username = body.username
    source.enabled = True
    if body.secret and body.secret.get_secret_value():
        source.credential_cipher = encrypt(request, body.secret.get_secret_value())
    elif body.clearSecret:
        source.credential_cipher = None
    source.version += 1
    source.last_error = None
    db.commit()
    return source_payload(source, request.app.state.connectors)


@router.post('/sources/{source_id}/disconnect', tags=['Sources'], dependencies=[SignedInRequired])
def disconnect_source(source_id: str, db: Session = Depends(get_db)):
    if source_id == 'ado':
        raise HTTPException(400, 'Manage your personal Azure connections in the Azure section.')
    source = db.scalar(select(SourceConnection).where(SourceConnection.id == source_id).with_for_update())
    if not source:
        raise HTTPException(404, 'Source not found.')
    source.enabled = False
    source.credential_cipher = None
    source.version += 1
    db.commit()
    return {'ok': True}


@router.post('/workstreams', tags=['Workstreams'], status_code=201, dependencies=[SignedInRequired])
def create_workstream(body: WorkstreamInput, db: Session = Depends(get_db)):
    values = body.model_dump(exclude={'version'})
    record = Workstream(id=new_id(), short=body.name[:2].upper(), position=(db.scalar(select(func.max(Workstream.position))) or 0) + 1, **values)
    db.add(record)
    db.commit()
    return {'id': record.id, 'version': record.version}


@router.put('/workstreams/{stream_id}', tags=['Workstreams'], dependencies=[SignedInRequired])
def update_workstream(stream_id: str, body: WorkstreamInput, db: Session = Depends(get_db)):
    record = db.scalar(select(Workstream).where(Workstream.id == stream_id).with_for_update())
    if not record:
        raise HTTPException(404, 'Workstream not found.')
    if body.version != record.version:
        raise HTTPException(409, 'This workstream changed. Reload its details.')
    for key, value in body.model_dump(exclude={'version'}).items():
        setattr(record, key, value)
    record.version += 1
    db.commit()
    return {'id': record.id, 'version': record.version}


@router.delete('/workstreams/{stream_id}', tags=['Workstreams'], dependencies=[SignedInRequired])
def delete_workstream(stream_id: str, db: Session = Depends(get_db)):
    record = db.get(Workstream, stream_id)
    if not record:
        raise HTTPException(404, 'Workstream not found.')
    db.delete(record)
    db.commit()
    return {'ok': True}


@router.post('/pulls', tags=['Data pulls'])
async def pull(body: PullInput, request: Request, auth: SignedIn = Depends(require_session)):
    return await pull_now(request.app, auth.user.id, body)


@router.get('/pulls', tags=['Data pulls'])
def pull_history(auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    return [run_payload(run) for run in db.scalars(select(PullRun).where(PullRun.user_id == auth.user.id).order_by(PullRun.started_at.desc()).limit(30))]


@router.get('/pulls/{run_id}', tags=['Data pulls'])
def pull_status(run_id: str, auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    run = db.get(PullRun, run_id)
    if not run or run.user_id != auth.user.id:
        raise HTTPException(404, 'Data pull not found.')
    return run_payload(run)
