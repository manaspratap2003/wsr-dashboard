import asyncio
import hashlib
import json
import logging
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import BACKEND_ROOT
from ..models import SavedReport
from ..schemas import ExportInput
from ..security import SignedIn, get_db, require_session
from ..services.workspace import report_payload, workspace_payload

router = APIRouter(prefix='/reports', tags=['Reports'])
logger = logging.getLogger(__name__)


@router.post('', status_code=201)
async def export_report(body: ExportInput, request: Request, auth: SignedIn = Depends(require_session)):
    settings = request.app.state.settings
    with request.app.state.db() as db:
        # REPEATABLE READ makes every table read part of one coherent render snapshot.
        db.connection(execution_options={'isolation_level': 'REPEATABLE READ'})
        snapshot = workspace_payload(db, body.period.isoformat(), settings, request.app.state.connectors, auth.user.id)
        if any(index >= len(snapshot['slides']) for index in body.selection):
            raise HTTPException(400, 'The selected slide is unavailable. Refresh the presentation preview.')
        if body.slide_ids is not None and body.slide_ids != [snapshot['slides'][index]['id'] for index in body.selection]:
            raise HTTPException(409, 'The slide list changed. Refresh the presentation preview before exporting.')
        report = SavedReport(user_id=auth.user.id, title=body.title, period=body.period.isoformat(), created_at=datetime.now(timezone.utc).isoformat(), snapshot=snapshot, selection=body.selection)
        db.add(report)
        db.commit()
        report_id = report.id
    settings.storage_path.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination = settings.storage_path / f'{report_id}.pptx'
    process = None
    try:
        with tempfile.TemporaryDirectory(dir=settings.storage_path) as temporary:
            folder = Path(temporary)
            document = folder / 'input.json'
            output = folder / 'output.pptx'
            document.write_text(json.dumps({'workspace': snapshot, 'selection': body.selection, 'title': body.title, 'author': auth.user.name}))
            process = await asyncio.create_subprocess_exec(settings.node_bin, str(BACKEND_ROOT / 'renderer' / 'render-presentation.mjs'), str(document), str(output), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            _, stderr_bytes = await asyncio.wait_for(process.communicate(), timeout=90)
            if process.returncode != 0 or not zipfile.is_zipfile(output):
                err_text = (stderr_bytes or b'').decode('utf-8', errors='replace')[:400]
                logger.error('Presentation renderer failed (rc=%s): %s', process.returncode, err_text)
                raise RuntimeError('Presentation renderer failed')
            digest = hashlib.sha256(output.read_bytes()).hexdigest()
            os.replace(output, destination)
            destination.chmod(0o600)
        with request.app.state.db() as db:
            report = db.get(SavedReport, report_id)
            if not report:
                raise RuntimeError('Report record missing after render')
            report.status = 'ready'
            report.digest = digest
            db.commit()
            return report_payload(report)
    except BaseException:
        if process and process.returncode is None:
            process.kill()
            await process.wait()
        destination.unlink(missing_ok=True)
        with request.app.state.db() as db:
            report = db.get(SavedReport, report_id)
            if report:
                report.status = 'failed'
                db.commit()
        raise HTTPException(500, 'The presentation could not be generated. Please try again.')


@router.get('', dependencies=[Depends(require_session)])
def history(db: Session = Depends(get_db)):
    return [report_payload(report) for report in db.scalars(select(SavedReport).order_by(SavedReport.created_at.desc()).limit(50))]


@router.get('/{report_id}/snapshot', dependencies=[Depends(require_session)])
def report_snapshot(report_id: str, db: Session = Depends(get_db)):
    report = db.get(SavedReport, report_id)
    if not report:
        raise HTTPException(404, 'Report not found.')
    return {'report': report_payload(report), 'workspace': report.snapshot, 'selection': report.selection}


@router.get('/{report_id}/download', dependencies=[Depends(require_session)])
def download(report_id: str, request: Request, db: Session = Depends(get_db)):
    report = db.get(SavedReport, report_id)
    if not report or report.status != 'ready':
        raise HTTPException(404, 'The presentation is not available.')
    path = request.app.state.settings.storage_path / f'{report.id}.pptx'
    if not path.is_file():
        raise HTTPException(404, 'The saved presentation file is missing.')
    safe_title = ''.join(character for character in report.title if character.isalnum() or character in ' -_').strip() or 'Weekly-Report'
    return FileResponse(path, media_type='application/vnd.openxmlformats-officedocument.presentationml.presentation', filename=f'{safe_title}-{report.period}.pptx', headers={'ETag': f'"{report.digest}"', 'Cache-Control': 'private, no-store'})
