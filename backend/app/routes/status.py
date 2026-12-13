from datetime import date

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..security import SignedIn, get_db, require_session
from ..services.status import check_sources, status_payload
from ..services.workspace import current_period, get_period

router = APIRouter(prefix='/status', tags=['API status'])


@router.get('')
def status(request: Request, period: date | None = None, db: Session = Depends(get_db), auth: SignedIn = Depends(require_session)):
    selected = period.isoformat() if period else current_period(request.app.state.settings.report_timezone)
    get_period(db, selected)
    return status_payload(db, selected, request.app, auth.user.id)


@router.post('/check')
async def check(request: Request, period: date, db: Session = Depends(get_db), auth: SignedIn = Depends(require_session)):
    get_period(db, period.isoformat())
    return await check_sources(request.app, period.isoformat(), auth.user.id)


@router.get('/ai')
def ai_status(request: Request, auth: SignedIn = Depends(require_session)):
    settings = request.app.state.settings
    return {
        'enabled': bool(settings.openai_enabled),
        'active': bool(settings.ai_active),
        'model': settings.openai_model,
        'has_key': bool(settings.openai_api_key.get_secret_value().strip())
    }
