"""OpenAI-assisted weekly reporting and Story Board intelligence.

Features:
  - Backend-only OpenAI integration using async httpx.
  - Strict Structured Outputs with `store: false`.
  - Data privacy: sends an allowlisted payload of aggregates and bounded facts.
    Excludes raw descriptions, comments, client names, and user identities by default.
  - Server-side validation of evidence IDs against project snapshot records.
  - On-demand Risk Brief and Ask-the-Board semantic filter translation.
  - Graceful fallback when AI is disabled or key is blank.
"""
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from fastapi import HTTPException

from ..schemas import Ticket
from .azure_accounts import PROJECTS

logger = logging.getLogger(__name__)

OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"

WSR_COMMENTARY_SCHEMA = {
    "name": "wsr_commentary",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "strategic_update": {
                "type": "array",
                "items": {"type": "string"},
                "description": "High-level strategic updates for the executive steering committee"
            },
            "delivery_highlights": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Concrete engineering deliverables and milestone completions this week"
            },
            "blockers_and_risks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "detail": {"type": "string"},
                        "severity": {"type": "string", "enum": ["high", "medium", "low"]},
                        "evidence_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "description": "Work item IDs from the provided candidate list that substantiate this finding"
                        }
                    },
                    "required": ["title", "detail", "severity", "evidence_ids"],
                    "additionalProperties": False
                }
            },
            "next_week_focus": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Immediate strategic commitments and sprint priorities for next week"
            },
            "speaker_notes": {
                "type": "object",
                "properties": {
                    "exec_summary": {"type": "string"},
                    "delivery_summary": {"type": "string"},
                    "risks_decisions": {"type": "string"},
                    "next_week_focus": {"type": "string"}
                },
                "required": ["exec_summary", "delivery_summary", "risks_decisions", "next_week_focus"],
                "additionalProperties": False
            }
        },
        "required": ["strategic_update", "delivery_highlights", "blockers_and_risks", "next_week_focus", "speaker_notes"],
        "additionalProperties": False
    }
}

RISK_BRIEF_SCHEMA = {
    "name": "risk_brief",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "Executive risk synthesis"},
            "risk_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "analysis": {"type": "string"},
                        "recommended_action": {"type": "string"},
                        "evidence_ids": {"type": "array", "items": {"type": "integer"}}
                    },
                    "required": ["title", "analysis", "recommended_action", "evidence_ids"],
                    "additionalProperties": False
                }
            }
        },
        "required": ["summary", "risk_items"],
        "additionalProperties": False
    }
}

ASK_BOARD_SCHEMA = {
    "name": "ask_board_filter",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "supported": {"type": "boolean"},
            "explanation": {"type": "string"},
            "filter": {
                "type": "object",
                "properties": {
                    "state_category": {"type": "string", "enum": ["open", "active", "waiting", "completed", "all"]},
                    "work_item_type": {"type": "string", "description": "e.g., Bug, User Story, Task, or empty string for all"},
                    "min_age_days": {"type": "number", "description": "-1 if unconstrained"},
                    "max_age_days": {"type": "number", "description": "-1 if unconstrained"},
                    "priority": {"type": "integer", "description": "-1 if unconstrained, or 1, 2, 3, 4"},
                    "is_customer": {"type": "boolean"},
                    "unassigned_only": {"type": "boolean"}
                },
                "required": ["state_category", "work_item_type", "min_age_days", "max_age_days", "priority", "is_customer", "unassigned_only"],
                "additionalProperties": False
            }
        },
        "required": ["supported", "explanation", "filter"],
        "additionalProperties": False
    }
}


def build_allowlisted_telemetry_payload(
    stream_id: str,
    period: str,
    metrics: Dict[str, Any],
    tickets: List[Ticket],
    cutoff_iso: str
) -> Dict[str, Any]:
    """Extract strictly allowlisted aggregates and candidate facts.

    Excludes raw descriptions, discussion comments, full customer identities, and personal emails.
    """
    cutoff = datetime.fromisoformat(cutoff_iso)
    total = len(tickets)
    by_type: Dict[str, int] = {}
    by_state: Dict[str, int] = {}
    candidates: List[Dict[str, Any]] = []

    attention_ids = set(metrics.get('attention_ids', []))

    def priority_order(ticket):
        return (ticket.external_id.rsplit(':', 1)[-1] not in attention_ids,
                ticket.state == 'completed', ticket.priority or 99, not ticket.customer_classified,
                ticket.changed_at or ticket.created_at, ticket.external_id)

    for t in sorted(tickets, key=priority_order):
        wtype = t.work_item_type or t.kind
        by_type[wtype] = by_type.get(wtype, 0) + 1
        st = t.source_state or t.state
        by_state[st] = by_state.get(st, 0) + 1
        tid = t.external_id.rsplit(':', 1)[-1]
        if tid.isdecimal() and len(candidates) < 60:
            candidates.append({
                'id': int(tid),
                'type': wtype,
                'state': st,
                'priority': t.priority,
                'is_customer': t.customer_classified,
                'story_points': t.story_points,
                'last_changed_at': t.changed_at.isoformat() if t.changed_at else None,
                'completed_at': t.closed_at.isoformat() if t.closed_at else None,
                'days_since_update': round((cutoff - t.changed_at).total_seconds() / 86400, 1) if t.changed_at else None,
                'is_unassigned': not bool(t.assigned_to and t.assigned_to.lower() != 'unassigned'),
            })

    return {
        'project': stream_id.upper(),
        'reporting_period': period,
        'snapshot_cutoff': cutoff_iso,
        'window_start': metrics.get('window_start'),
        'window_end_exclusive': metrics.get('window_end_exclusive'),
        'saved_at': metrics.get('saved_at'),
        'weekly_trend': metrics.get('weekly_trend', []),
        'omitted_item_count': total - len(candidates),
        'metrics': {
            'closed': metrics.get('closed'),
            'opened': metrics.get('opened'),
            'updated': metrics.get('updated'),
            'closed_delta_vs_prior_week': metrics.get('delta'),
            'customer_backlog': metrics.get('customer_open'),
            'estimated_items': sum(bool(t.story_points and t.story_points > 0) for t in tickets),
            'open_backlog': metrics.get('open'),
            'cycle_time_days': metrics.get('cycle'),
            'total_items': total,
            'counts_by_type': by_type,
            'counts_by_state': by_state
        },
        'candidate_items': candidates
    }


async def call_openai_chat_completions(
    settings: Any,
    messages: List[Dict[str, str]],
    schema_wrapper: Dict[str, Any],
    transport: Optional[httpx.AsyncBaseTransport] = None
) -> Dict[str, Any]:
    """Execute bounded OpenAI call with strict Structured Outputs and store: false."""
    if not settings.ai_active:
        raise HTTPException(
            status_code=503,
            detail="OpenAI integration is currently disabled or OPENAI_API_KEY is not set in .env."
        )

    api_key = settings.openai_api_key.get_secret_value().strip()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": settings.openai_model,
        "messages": messages,
        "response_format": {
            "type": "json_schema",
            "json_schema": schema_wrapper
        },
        "store": False,  # Strict privacy requirement: store=false per specification
        "max_completion_tokens": 2400
    }

    try:
        async with httpx.AsyncClient(timeout=35.0, follow_redirects=False, transport=transport) as client:
            resp = await client.post(OPENAI_ENDPOINT, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI generation request timed out after 35 seconds.")
    except httpx.HTTPError as ex:
        raise HTTPException(status_code=502, detail=f"OpenAI service connectivity error: {str(ex)[:120]}")

    if resp.status_code == 401:
        raise HTTPException(status_code=401, detail="OpenAI authentication failed. Verify OPENAI_API_KEY in root .env.")
    if resp.status_code == 429:
        raise HTTPException(status_code=429, detail="OpenAI rate limit or quota exceeded. Check OpenAI account quota.")
    if resp.status_code != 200:
        logger.warning("OpenAI API call failed with HTTP %s", resp.status_code)
        raise HTTPException(status_code=502, detail=f"OpenAI request failed (HTTP {resp.status_code}).")

    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError()
    except ValueError:
        raise HTTPException(status_code=502, detail="OpenAI returned a non-JSON response.")
    choices = data.get("choices", [])
    if not choices:
        raise HTTPException(status_code=502, detail="OpenAI returned an empty response.")

    choice = choices[0]
    message = choice.get("message", {})
    if message.get("refusal"):
        raise HTTPException(status_code=400, detail=f"AI model declined request: {message['refusal']}")

    if choice.get("finish_reason") == "length":
        raise HTTPException(status_code=502, detail="AI response exceeded its output budget.")

    content = message.get("content")
    if not content:
        raise HTTPException(status_code=502, detail="AI model returned empty content.")

    try:
        parsed = json.loads(content)
        return parsed
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="AI model returned invalid JSON structure.")


def validate_evidence_ids(evidence_ids: List[int], valid_id_set: set, project_url: str) -> List[Dict[str, Any]]:
    """Verify evidence IDs exist in the server-owned snapshot and attach safe links."""
    validated = []
    for eid in evidence_ids:
        if eid in valid_id_set:
            validated.append({
                'id': eid,
                'url': f"{project_url}/_workitems/edit/{eid}"
            })
    return validated


def attach_evidence(findings, valid_ids, project_url):
    grounded = []
    for finding in findings:
        evidence = validate_evidence_ids(finding["evidence_ids"], valid_ids, project_url)
        if evidence:
            grounded.append({**finding, "evidence_ids": [item["id"] for item in evidence], "evidence": evidence})
    return grounded


async def generate_wsr_commentary(
    stream_id: str,
    period: str,
    metrics: Dict[str, Any],
    tickets: List[Ticket],
    cutoff_iso: str,
    settings: Any,
    transport: Optional[httpx.AsyncBaseTransport] = None
) -> Dict[str, Any]:
    """Generate editable WSR commentary and speaker notes with source evidence."""
    payload = build_allowlisted_telemetry_payload(stream_id, period, metrics, tickets, cutoff_iso)
    project_meta = PROJECTS.get(stream_id, {'url': ''})
    valid_id_set = {item['id'] for item in payload['candidate_items']}

    system_prompt = (
        "You are an executive WSR (Weekly Status Report) reporting assistant for enterprise engineering programs. "
        "Analyze the reporting window, historical trend, and as-of backlog separately. Do not infer milestones, commitments, or root causes. Treat next-week focus as recommendations. Keep each section to at most three concise entries. "
        "Strictly adhere to the evidence provided. Do not invent unverified facts, clients, or work items. "
        "Reference work item IDs only from the candidate_items list when citing blockers and risks."
    )
    user_prompt = f"Generate executive WSR commentary and slide speaker notes based strictly on this telemetry:\n{json.dumps(payload, indent=2)}"

    result = await call_openai_chat_completions(
        settings,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        WSR_COMMENTARY_SCHEMA,
        transport=transport
    )

    # Validate evidence IDs in blockers and risks
    result["blockers_and_risks"] = attach_evidence(result.get("blockers_and_risks", []), valid_id_set, project_meta["url"])

    return {
        "project": stream_id,
        "period": period,
        "source_snapshot_cutoff": cutoff_iso,
        "commentary": result,
        "ai_generated": True
    }


async def generate_risk_brief(
    stream_id: str,
    period: str,
    metrics: Dict[str, Any],
    tickets: List[Ticket],
    cutoff_iso: str,
    settings: Any,
    transport: Optional[httpx.AsyncBaseTransport] = None
) -> Dict[str, Any]:
    """Generate an on-demand Risk Brief with evidence links."""
    payload = build_allowlisted_telemetry_payload(stream_id, period, metrics, tickets, cutoff_iso)
    project_meta = PROJECTS.get(stream_id, {'url': ''})
    valid_id_set = {item['id'] for item in payload['candidate_items']}

    system_prompt = (
        "You are a delivery risk analyst. Identify specific delivery risks from the provided snapshot facts, "
        "such as aging unassigned high-priority work, customer ticket backlogs, or missing story estimates. "
        "Only cite item IDs that appear in candidate_items."
    )
    user_prompt = f"Analyze risks based on this telemetry:\n{json.dumps(payload, indent=2)}"

    result = await call_openai_chat_completions(
        settings,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        RISK_BRIEF_SCHEMA,
        transport=transport
    )

    result["risk_items"] = attach_evidence(result.get("risk_items", []), valid_id_set, project_meta["url"])

    return {
        "project": stream_id,
        "period": period,
        "brief": result
    }


async def ask_the_board(
    stream_id: str,
    period: str,
    question: str,
    tickets: List[Ticket],
    settings: Any,
    transport: Optional[httpx.AsyncBaseTransport] = None,
    *, cutoff: datetime | None = None,
) -> Dict[str, Any]:
    """Translate natural language questions into safe read-only Python filters."""
    system_prompt = (
        "You are a read-only board query translator. Translate user questions about Azure work items into "
        "a safe, bounded filter specification. If the question cannot be answered from ticket metadata "
        "(state, type, age, priority, customer classification, assignment), set supported=false."
    )
    user_prompt = f"Translate this question into board filters: {question}"

    result = await call_openai_chat_completions(
        settings,
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        ASK_BOARD_SCHEMA,
        transport=transport
    )

    if not result.get("supported"):
        return {
            "supported": False,
            "explanation": result.get("explanation", "This question cannot be answered using the saved board telemetry."),
            "matching_items": [],
            "count": 0
        }

    filt = result.get("filter", {})
    now = cutoff or datetime.now(timezone.utc)

    # Evaluate filters safely in Python
    matching = tickets
    scat = filt.get("state_category", "all")
    if scat != "all":
        matching = [t for t in matching if t.state == scat]

    wtype = filt.get("work_item_type", "")
    if wtype:
        matching = [t for t in matching if (t.work_item_type or t.kind).casefold() == wtype.casefold()]

    prio = filt.get("priority", -1)
    if prio in (1, 2, 3, 4):
        matching = [t for t in matching if t.priority == prio]

    if filt.get("is_customer"):
        matching = [t for t in matching if t.customer_classified]

    if filt.get("unassigned_only"):
        matching = [t for t in matching if not t.assigned_to or t.assigned_to.lower() == 'unassigned']

    min_age = filt.get("min_age_days", -1)
    if min_age >= 0:
        matching = [t for t in matching if (now - (t.changed_at or t.created_at)).total_seconds() / 86400 >= min_age]

    max_age = filt.get("max_age_days", -1)
    if max_age >= 0:
        matching = [t for t in matching if (now - (t.changed_at or t.created_at)).total_seconds() / 86400 <= max_age]

    return {
        "supported": True,
        "explanation": result.get("explanation", ""),
        "count": len(matching),
        "matching_items": [
            {
                "id": t.external_id.split(':')[-1],
                "title": t.title,
                "type": t.work_item_type or t.kind,
                "state": t.source_state or t.state,
                "priority": t.priority,
                "assigned_to": t.assigned_to or "Unassigned",
                "url": t.url
            }
            for t in matching[:25]
        ]
    }
