"""Tests for OpenAI-assisted weekly reporting, Risk Briefs, and Ask the Board."""
import pytest
from app.schemas import Ticket
from app.services.ai_reporting import (
    build_allowlisted_telemetry_payload,
    validate_evidence_ids,
    WSR_COMMENTARY_SCHEMA,
    RISK_BRIEF_SCHEMA,
    ASK_BOARD_SCHEMA
)
from datetime import datetime, timezone


def test_allowlisted_telemetry_payload_excludes_private_fields():
    now = datetime.now(timezone.utc)
    ticket = Ticket(
        external_id="sgsintl:999",
        workstream_id="df",
        title="Super Secret Internal Project Title That Should Not Leak",
        work_item_type="Bug",
        state="active",
        created_at=now,
        priority=1,
        assigned_to="alice@confidential.com",
        client="Sensitive Client Name"
    )

    payload = build_allowlisted_telemetry_payload("df", "2026-11-20", {"closed": 5, "open": 10}, [ticket], now.isoformat())

    # Verify aggregates are present
    assert payload["project"] == "DF"
    assert payload["metrics"]["closed"] == 5

    # Verify no raw titles, emails, client names in candidates
    candidate = payload["candidate_items"][0]
    assert candidate["id"] == 999
    assert candidate["type"] == "Bug"
    assert candidate["state"] == "active"
    assert "title" not in candidate
    assert "alice@confidential.com" not in str(candidate)
    assert "Sensitive Client Name" not in str(candidate)


def test_evidence_id_validation_strips_hallucinated_ids():
    valid_ids = {101, 102}
    raw_evidence_ids = [101, 999999]  # 999999 is hallucinated / invalid

    validated = validate_evidence_ids(raw_evidence_ids, valid_ids, "https://dev.azure.com/org/proj")

    assert len(validated) == 1
    assert validated[0]["id"] == 101
    assert validated[0]["url"] == "https://dev.azure.com/org/proj/_workitems/edit/101"


def test_ai_status_and_disabled_state(signed_in):
    # Verify AI status returns clean info without leaking secret key
    res = signed_in.get('/api/status/ai')
    assert res.status_code == 200
    data = res.json()
    assert "enabled" in data
    assert "model" in data
    assert "has_key" in data
    assert "key" not in data
    assert "secret" not in data

    # When AI is disabled, generate-commentary should cleanly return 503 with explanation
    gen_res = signed_in.post('/api/workstreams/df/ai/generate-commentary', json={"period": "2026-11-20"})
    assert gen_res.status_code == 503
    assert "OpenAI integration is currently disabled" in gen_res.json()["detail"]
