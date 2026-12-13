"""Tests for Azure Story Board APIs, classification rules, and on-demand details."""
from datetime import datetime, timezone, timedelta
import json
import pytest
from app.models import SourceSnapshot, ReportPeriod, AzureAccount
from app.schemas import PullBatch, Ticket
from app.services.azure_accounts import PROJECTS
from app.services.customer_rules import parse_rule, classify_ticket, apply_classification
from app.services.story_board import compute_board_analysis, filter_and_paginate_items


def test_customer_ticket_classification_rules():
    # 1. Unset rule
    assert parse_rule(None) is None
    assert parse_rule("") is None

    # 2. Rule parsing
    assert parse_rule("tag:Customer") == ("tag", "Customer")
    assert parse_rule("type:Bug") == ("type", "Bug")
    assert parse_rule("area:SGSCO.Dragonfly\\Client") == ("area", "SGSCO.Dragonfly\\Client")
    assert parse_rule("invalid_no_colon") is None

    now = datetime.now(timezone.utc)
    t1 = Ticket(
        external_id="sgsintl:101",
        workstream_id="df",
        title="Payment issue",
        work_item_type="User Story",
        state="active",
        created_at=now,
        tags=["client", "Customer", "billing"]
    )
    t2 = Ticket(
        external_id="sgsintl:102",
        workstream_id="df",
        title="Crash bug",
        work_item_type="Customer Issue",
        state="open",
        created_at=now,
        tags=["production"]
    )
    t3 = Ticket(
        external_id="sgsintl:103",
        workstream_id="df",
        title="Config task",
        work_item_type="Task",
        state="completed",
        created_at=now,
        closed_at=now,
        area_path="SGSCO.Dragonfly\\Client\\Enterprise"
    )

    # Tag rule match
    is_cust, name = classify_ticket(t1, ("tag", "customer"))
    assert is_cust is True
    assert name == "Customer"

    # Type rule match
    is_cust, name = classify_ticket(t2, ("type", "customer issue"))
    assert is_cust is True
    assert name == "Customer Issue"

    # Area rule match
    is_cust, name = classify_ticket(t3, ("area", "SGSCO.Dragonfly\\Client"))
    assert is_cust is True
    assert name == "SGSCO.Dragonfly\\Client\\Enterprise"

    # Non-match
    is_cust, name = classify_ticket(t1, ("type", "Customer Issue"))
    assert is_cust is False


def test_board_analysis_calculations():
    now = datetime.now(timezone.utc)
    cutoff = now

    t_active = Ticket(
        external_id="sgsintl:201",
        workstream_id="df",
        title="Active feature",
        work_item_type="User Story",
        state="active",
        created_at=now - timedelta(days=20),
        changed_at=now - timedelta(days=15),  # 15 days inactive
        story_points=5.0,
        assigned_to="Jane Doe",
        board_column="In Progress"
    )
    t_inactive_7d = Ticket(
        external_id="sgsintl:202",
        workstream_id="df",
        title="Stale task",
        work_item_type="Task",
        state="open",
        created_at=now - timedelta(days=10),
        changed_at=now - timedelta(days=8),  # 8 days inactive
        story_points=3.0,
        assigned_to="Jane Doe",
        board_column="New"
    )
    t_completed = Ticket(
        external_id="sgsintl:203",
        workstream_id="df",
        title="Closed story",
        work_item_type="User Story",
        state="completed",
        created_at=now - timedelta(days=5),
        closed_at=now - timedelta(seconds=1),
        story_points=2.0,
        board_column="Done"
    )

    board_meta = {
        "columns": [
            {"id": "c1", "name": "New", "wip_limit": 1, "column_type": "incoming"},
            {"id": "c2", "name": "In Progress", "wip_limit": 0, "column_type": "inProgress"},
            {"id": "c3", "name": "Done", "wip_limit": 0, "column_type": "outgoing"},
        ]
    }

    analysis = compute_board_analysis([t_active, t_inactive_7d, t_completed], board_meta, cutoff)

    assert analysis["total_tickets"] == 3
    assert analysis["open_count"] == 2
    assert analysis["completed_count"] == 1
    assert analysis["inactive_7d_count"] == 2  # 15d and 8d are both >= 7d
    assert analysis["inactive_14d_count"] == 1  # 15d is >= 14d

    # WIP distribution check
    new_col = next(c for c in analysis["column_distribution"] if c["name"] == "New")
    assert new_col["count"] == 1
    assert new_col["is_exceeded"] is False


def test_story_board_api_summary_and_items(signed_in):
    # Test board summary API
    res = signed_in.get('/api/workstreams/df/boards/summary?period=2026-11-20')
    assert res.status_code == 200
    data = res.json()
    assert data["stream_id"] == "df"
    assert "analysis" in data
    assert "board" in data
    assert "columns" in data["board"]

    # Test board items pagination and view filter
    items_res = signed_in.get('/api/workstreams/df/boards/items?period=2026-11-20&view=backlog&page=1&page_size=10')
    assert items_res.status_code == 200
    items_data = items_res.json()
    assert "items" in items_data
    assert "total" in items_data
    assert "page" in items_data


def test_item_detail_project_isolation(signed_in):
    # Non-existent project
    res = signed_in.get('/api/workstreams/unknown/boards/items/1234')
    assert res.status_code == 404


def test_delivery_pulse_uses_saved_week_and_ranks_actionable_items():
    from app.services.story_board import delivery_pulse

    cutoff = datetime(2026, 11, 20, 18, tzinfo=timezone.utc)
    aged = Ticket(external_id='df:2', workstream_id='df', state='active', priority=2,
                  created_at=datetime(2026, 10, 1, tzinfo=timezone.utc))
    new = Ticket(external_id='df:1', workstream_id='df', state='active', priority=1,
                 created_at=datetime(2026, 11, 18, tzinfo=timezone.utc),
                 changed_at=datetime(2026, 11, 19, tzinfo=timezone.utc))
    future = Ticket(external_id='df:3', workstream_id='df', state='open', priority=1,
                    created_at=datetime(2026, 11, 21, tzinfo=timezone.utc))
    pulse = delivery_pulse([aged, new, future], '2026-11-20', 'Asia/Kolkata', cutoff)
    assert pulse['opened'] == pulse['updated'] == 1
    assert [item['id'] for item in pulse['attention']] == ['1', '2']
