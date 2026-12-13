"""Story Board & AI Reporting API endpoints for Azure DevOps projects.

Features:
  - Board Summary with column WIP, inactivity analysis (7d/14d), estimates, assignee workload.
  - Paginated items for Customer Tickets, User Stories (Kanban), and Backlog & Defects.
  - On-demand item detail with project isolation security check.
  - Live Azure catalog separate from weekly KPI snapshots.
  - OpenAI-assisted WSR commentary, on-demand risk briefs, and Ask the Board semantic queries.
"""
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SourceConnection
from ..schemas import InputModel, PullBatch
from ..security import SignedIn, get_db, require_session
from ..services.ai_reporting import (
    ask_the_board,
    generate_risk_brief,
    generate_wsr_commentary,
)
from ..services.azure_accounts import PROJECTS, user_pat
from ..services.azure_boards import resolve_project_board
from ..services.azure_snapshot import saved_azure_snapshot
from ..services.customer_rules import apply_classification, get_rule_for_project
from ..services.item_detail import fetch_item_detail
from ..services.metrics import aggregate, window
from ..services.story_board import compute_board_analysis, delivery_pulse, fetch_live_catalog, filter_and_paginate_items

router = APIRouter(prefix='/workstreams/{stream_id}', tags=['Azure Story Board'])


class AiPromptInput(InputModel):
    period: date
    question: Optional[str] = Field(default=None, max_length=500)


@router.get('/boards/summary')
async def board_summary(
    stream_id: str,
    request: Request,
    period: date = Query(...),
    auth: SignedIn = Depends(require_session),
    db: Session = Depends(get_db)
):
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')

    period = period.isoformat()
    settings = request.app.state.settings
    snapshot, batch = saved_azure_snapshot(db, period)
    raw_tickets = [t for t in batch.tickets if t.workstream_id == stream_id] if batch else []

    rule_str = get_rule_for_project(settings, stream_id)
    tickets = apply_classification(raw_tickets, rule_str)

    token = user_pat(db, auth.user.id, stream_id, settings)
    connector = getattr(request.app.state.connectors, '_adapters', {}).get('ado')
    transport = getattr(connector, 'transport', None)

    board_meta = await resolve_project_board(stream_id, token, settings, transport=transport)

    _, period_end = window(period, settings.report_timezone)
    cutoff = min(batch.snapshot_cutoff or period_end, period_end) if batch else min(datetime.now(timezone.utc), period_end)
    analysis = compute_board_analysis(tickets, board_meta, cutoff)

    return {
        'stream_id': stream_id,
        'project': PROJECTS[stream_id],
        'period': period,
        'board': board_meta,
        'customer_rule': rule_str,
        'customer_rule_configured': bool(rule_str),
        'snapshot_cutoff': cutoff.isoformat(),
        'pulled_at': snapshot.pulled_at if snapshot else None,
        'total_saved_tickets': len(tickets),
        'analysis': analysis,
        'pulse': delivery_pulse(tickets, period, settings.report_timezone, cutoff) if batch and (stream_id in batch.covered_workstreams or raw_tickets) else None,
        'warnings': batch.warnings if batch else []
    }


@router.get('/boards/items')
def board_items(
    stream_id: str,
    request: Request,
    period: date = Query(...),
    view: str = Query('backlog'),
    search: str = Query(''),
    item_type: str = Query(''),
    state: str = Query(''),
    priority: Optional[int] = Query(None),
    iteration: str = Query(''),
    assignee: str = Query(''),
    tag: str = Query(''),
    customer_only: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=100),
    auth: SignedIn = Depends(require_session),
    db: Session = Depends(get_db)
):
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')

    period = period.isoformat()
    settings = request.app.state.settings
    snapshot, batch = saved_azure_snapshot(db, period)
    raw_tickets = [t for t in batch.tickets if t.workstream_id == stream_id] if batch else []

    rule_str = get_rule_for_project(settings, stream_id)
    tickets = apply_classification(raw_tickets, rule_str)

    return filter_and_paginate_items(
        tickets,
        view=view,
        search=search,
        item_type=item_type,
        state=state,
        priority=priority,
        iteration=iteration,
        assignee=assignee,
        tag=tag,
        customer_only=customer_only,
        page=page,
        page_size=page_size
    )


@router.get('/boards/items/{item_id}')
async def item_detail(
    stream_id: str,
    item_id: int,
    request: Request,
    auth: SignedIn = Depends(require_session),
    db: Session = Depends(get_db)
):
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')

    settings = request.app.state.settings
    token = user_pat(db, auth.user.id, stream_id, settings)
    if not token:
        raise HTTPException(401, f'Personal Access Token (PAT) for {PROJECTS[stream_id]["name"]} not configured.')

    connector = getattr(request.app.state.connectors, '_adapters', {}).get('ado')
    transport = getattr(connector, 'transport', None)

    return await fetch_item_detail(stream_id, item_id, token, transport=transport)


@router.get('/boards/live-catalog')
async def live_catalog(
    stream_id: str,
    request: Request,
    search: str = Query(''),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=100),
    auth: SignedIn = Depends(require_session),
    db: Session = Depends(get_db)
):
    """Separate live catalog query with explicit scope and freshness, outside weekly KPI calculations."""
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')

    settings = request.app.state.settings
    token = user_pat(db, auth.user.id, stream_id, settings)
    if not token:
        raise HTTPException(401, f'PAT for {PROJECTS[stream_id]["name"]} not configured.')

    connector = getattr(request.app.state.connectors, '_adapters', {}).get('ado')
    transport = getattr(connector, 'transport', None)
    return await fetch_live_catalog(stream_id, token, search=search, page=page, page_size=page_size, transport=transport)


def ai_snapshot(db, settings, stream_id, period):
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')
    if not settings.ai_active:
        raise HTTPException(503, 'OpenAI integration is currently disabled or OPENAI_API_KEY is not set in .env.')

    snapshot, batch = saved_azure_snapshot(db, period)
    rows = [t for t in batch.tickets if t.workstream_id == stream_id] if batch else []
    source = db.get(SourceConnection, 'ado')
    if (not batch or snapshot.source_version != source.version
            or (stream_id not in batch.covered_workstreams and not rows)
            or stream_id in batch.stale_workstreams):
        raise HTTPException(409, 'Pull this Azure project for the selected reporting week before drafting.')

    start, end = window(period, settings.report_timezone)
    cutoff = min(batch.snapshot_cutoff or end, end)
    tickets = apply_classification([t for t in rows if t.created_at < cutoff], get_rule_for_project(settings, stream_id))
    scoped = PullBatch(complete=True, capabilities=['tickets'], covered_workstreams=[stream_id], tickets=tickets)
    result = aggregate([('ado', scoped)], period, settings.report_timezone, cutoff=cutoff)
    pulse = delivery_pulse(tickets, period, settings.report_timezone, cutoff)
    context = {
        'updated': pulse['updated'],
        'customer_open': pulse['customer_open'] if get_rule_for_project(settings, stream_id) else None,
        'attention_ids': [item['id'] for item in pulse['attention'][:60]],
        **result['metrics'], 'window_start': start.isoformat(), 'window_end_exclusive': end.isoformat(),
        'saved_at': snapshot.pulled_at, 'weekly_trend': result['weeklyData'],
    }
    return tickets, cutoff, context


@router.post('/ai/generate-commentary')
async def ai_commentary(stream_id: str, body: AiPromptInput, request: Request,
                        auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    period = body.period.isoformat()
    settings = request.app.state.settings
    tickets, cutoff, context = ai_snapshot(db, settings, stream_id, period)
    return await generate_wsr_commentary(stream_id, period, context, tickets, cutoff.isoformat(), settings)


@router.post('/ai/risk-brief')
async def ai_risk_brief(stream_id: str, body: AiPromptInput, request: Request,
                        auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    period = body.period.isoformat()
    settings = request.app.state.settings
    tickets, cutoff, context = ai_snapshot(db, settings, stream_id, period)
    return await generate_risk_brief(stream_id, period, context, tickets, cutoff.isoformat(), settings)


@router.post('/ai/ask-board')
async def ai_ask_board(stream_id: str, body: AiPromptInput, request: Request,
                       auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    if not body.question or not body.question.strip():
        raise HTTPException(400, 'Question cannot be empty.')
    period = body.period.isoformat()
    settings = request.app.state.settings
    tickets, cutoff, _ = ai_snapshot(db, settings, stream_id, period)
    return await ask_the_board(stream_id, period, body.question.strip(), tickets, settings, cutoff=cutoff)
