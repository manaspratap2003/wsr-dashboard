"""Story Board services for Azure DevOps projects.

Provides:
  - Board Analysis: status/column distribution, WIP against limits, inactive items (7d/14d),
    iteration estimates & coverage, assignee workload, drilldown item lists.
  - Customer Tickets view with priority, age, and classification filters.
  - User Stories Kanban view with estimate, iteration, priority, and parent.
  - Backlog & Defects view with server-side search, filtering, and stable sorting.
  - Separate Live Azure Catalog view.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import HTTPException

from ..schemas import Ticket
from ..connectors.azure_http import AzureHttpClient, azure_object
from .azure_accounts import PROJECTS, project_wit_base
from .metrics import unresolved_at, window


def delivery_pulse(tickets, period, timezone_name, cutoff):
    start, end = window(period, timezone_name)
    end = min(end, cutoff)
    eligible = [t for t in tickets if t.state != 'cancelled' and t.created_at < end]
    unresolved = [t for t in eligible if unresolved_at(t, end)]
    attention = []
    for ticket in unresolved:
        age = (cutoff - (ticket.changed_at or ticket.created_at)).total_seconds() / 86400
        unassigned = not ticket.assigned_to or ticket.assigned_to.casefold() == 'unassigned'
        if ticket.priority in (1, 2) and (unassigned or age >= 14):
            attention.append({
                'id': ticket.external_id.rsplit(':', 1)[-1],
                'title': ticket.title,
                'priority': ticket.priority,
                'age_days': round(age, 1),
                'action': 'Assign an owner' if unassigned else 'Confirm next action',
                'url': ticket.url,
            })
    attention.sort(key=lambda item: (item['priority'], -item['age_days'], item['id']))
    has_changes = not eligible or any(t.changed_at for t in eligible)
    return {
        'has_change_history': has_changes,
        'window_start': start.isoformat(), 'cutoff': end.isoformat(),
        'opened': sum(start <= t.created_at < end for t in eligible),
        'completed': sum(bool(t.closed_at and start <= t.closed_at < end) for t in eligible),
        'updated': sum(bool(t.changed_at and start <= t.changed_at < end) for t in eligible) if has_changes else None,
        'customer_open': sum(t.customer_classified for t in unresolved),
        'attention': attention,
    }


def compute_board_analysis(
    tickets: List[Ticket],
    board_meta: Dict[str, Any],
    cutoff: datetime
) -> Dict[str, Any]:
    """Calculate thorough Board Analysis metrics from saved snapshot."""
    tickets = [ticket for ticket in tickets if ticket.state != 'cancelled' and ticket.created_at < cutoff]
    total_tickets = len(tickets)
    open_tickets = [ticket for ticket in tickets if unresolved_at(ticket, cutoff)]
    in_progress_tickets = [ticket for ticket in open_tickets if ticket.state in {'active', 'waiting'}]
    completed_tickets = [ticket for ticket in tickets if ticket.closed_at and ticket.closed_at < cutoff]

    # 1. Inactivity (7d and 14d) computed relative to snapshot_cutoff
    inactive_7d = []
    inactive_14d = []
    for t in open_tickets:
        ref_time = t.changed_at or t.created_at
        if ref_time:
            age_days = (cutoff - ref_time).total_seconds() / 86400.0
            tid = t.external_id.split(':')[-1]
            t_summary = {
                'id': tid,
                'title': t.title,
                'type': t.work_item_type or t.kind,
                'state': t.source_state or t.state,
                'priority': t.priority,
                'assigned_to': t.assigned_to or 'Unassigned',
                'age_days': round(age_days, 1),
                'url': t.url
            }
            if age_days >= 14:
                inactive_14d.append(t_summary)
            if age_days >= 7:
                inactive_7d.append(t_summary)

    # 2. WIP against column limits
    columns = board_meta.get('columns', [])
    col_distribution: List[Dict[str, Any]] = []
    for col in columns:
        c_name = col['name']
        c_limit = col.get('wip_limit', 0)
        c_type = col.get('column_type', 'inProgress')
        mappings = col.get('state_mappings', {})

        matching_items = []
        for t in tickets:
            # Check board_column field first, then state mapping, then state category
            if t.board_column and not col.get('category'):
                if t.board_column.casefold() == c_name.casefold():
                    matching_items.append(t)
            elif mappings and t.work_item_type in mappings and mappings[t.work_item_type].lower() == (t.source_state or '').lower():
                matching_items.append(t)
            elif col.get('category') and t.state == col['category']:
                matching_items.append(t)

        item_count = len(matching_items)
        is_exceeded = c_limit > 0 and item_count > c_limit
        col_distribution.append({
            'column_id': col['id'],
            'name': c_name,
            'count': item_count,
            'wip_limit': c_limit,
            'column_type': c_type,
            'is_exceeded': is_exceeded,
            'item_ids': [t.external_id.split(':')[-1] for t in matching_items]
        })

    # 3. Status Distribution
    status_counts: Dict[str, int] = {}
    for t in tickets:
        st = t.source_state or t.state.capitalize()
        status_counts[st] = status_counts.get(st, 0) + 1
    status_distribution = [{'state': k, 'count': v} for k, v in sorted(status_counts.items(), key=lambda x: -x[1])]

    # 4. Estimates by Iteration with Coverage
    iteration_map: Dict[str, Dict[str, Any]] = {}
    for t in tickets:
        iter_name = t.iteration_path or 'Unscheduled'
        if iter_name not in iteration_map:
            iteration_map[iter_name] = {'total': 0, 'estimated': 0, 'points': 0.0, 'items': []}
        rec = iteration_map[iter_name]
        rec['total'] += 1
        if t.story_points is not None and t.story_points > 0:
            rec['estimated'] += 1
            rec['points'] += t.story_points
        rec['items'].append(t.external_id.split(':')[-1])

    estimates_by_iteration = []
    for it_name, data in iteration_map.items():
        cov = round((data['estimated'] / data['total']) * 100, 1) if data['total'] > 0 else 0.0
        estimates_by_iteration.append({
            'iteration': it_name,
            'total_items': data['total'],
            'estimated_items': data['estimated'],
            'coverage_pct': cov,
            'total_points': round(data['points'], 1),
            'item_ids': data['items']
        })
    estimates_by_iteration.sort(key=lambda x: -x['total_items'])

    # 5. Workload by Assignee
    assignee_map: Dict[str, Dict[str, Any]] = {}
    for t in open_tickets:
        who = t.assigned_to or 'Unassigned'
        if who not in assignee_map:
            assignee_map[who] = {'open': 0, 'in_progress': 0, 'points': 0.0, 'item_ids': []}
        arec = assignee_map[who]
        arec['open'] += 1
        if t.state in {'active', 'waiting'}:
            arec['in_progress'] += 1
        if t.story_points:
            arec['points'] += t.story_points
        arec['item_ids'].append(t.external_id.split(':')[-1])

    workload_by_assignee = [
        {
            'assignee': k,
            'open_items': v['open'],
            'in_progress_items': v['in_progress'],
            'story_points': round(v['points'], 1),
            'item_ids': v['item_ids']
        }
        for k, v in sorted(assignee_map.items(), key=lambda x: -x[1]['open'])
    ]

    return {
        'total_tickets': total_tickets,
        'open_count': len(open_tickets),
        'in_progress_count': len(in_progress_tickets),
        'completed_count': len(completed_tickets),
        'column_distribution': col_distribution,
        'status_distribution': status_distribution,
        'inactive_7d_count': len(inactive_7d),
        'inactive_7d_items': inactive_7d,
        'inactive_14d_count': len(inactive_14d),
        'inactive_14d_items': inactive_14d,
        'estimates_by_iteration': estimates_by_iteration,
        'workload_by_assignee': workload_by_assignee
    }


def filter_and_paginate_items(
    tickets: List[Ticket],
    view: str = 'backlog',
    search: str = '',
    item_type: str = '',
    state: str = '',
    priority: Optional[int] = None,
    iteration: str = '',
    assignee: str = '',
    tag: str = '',
    customer_only: bool = False,
    page: int = 1,
    page_size: int = 25
) -> Dict[str, Any]:
    """Filter, sort, and paginate tickets with server-side query parameters."""
    filtered = tickets

    # View presets
    if view == 'customer':
        # Customer tickets take precedence or filter by customer classification
        if customer_only:
            filtered = [t for t in filtered if t.customer_classified]
    elif view == 'stories':
        # User stories Kanban view (stories, tasks, features)
        story_types = {'user story', 'story', 'product backlog item', 'requirement', 'task', 'feature'}
        filtered = [t for t in filtered if (t.work_item_type or '').strip().lower() in story_types or t.story_points is not None]

    # Search filter
    if search:
        s_lower = search.strip().lower()
        filtered = [
            t for t in filtered
            if s_lower in t.external_id.lower()
            or s_lower in t.title.lower()
            or (t.assigned_to and s_lower in t.assigned_to.lower())
            or (t.work_item_type and s_lower in t.work_item_type.lower())
            or any(s_lower in tag.lower() for tag in t.tags)
        ]

    # Property filters
    if item_type:
        filtered = [t for t in filtered if (t.work_item_type or '').casefold() == item_type.casefold()]
    if state:
        filtered = [t for t in filtered if (t.source_state or t.state).casefold() == state.casefold() or t.state == state]
    if priority is not None:
        filtered = [t for t in filtered if t.priority == priority]
    if iteration:
        filtered = [t for t in filtered if iteration.casefold() in (t.iteration_path or '').casefold()]
    if assignee:
        if assignee.lower() == 'unassigned':
            filtered = [t for t in filtered if not t.assigned_to or t.assigned_to.lower() == 'unassigned']
        else:
            filtered = [t for t in filtered if t.assigned_to and assignee.casefold() in t.assigned_to.casefold()]
    if tag:
        filtered = [t for t in filtered if any(tag.casefold() == tg.casefold() for tg in t.tags)]
    if customer_only and view != 'customer':
        filtered = [t for t in filtered if t.customer_classified]

    # Stable sorting: customer classified first, then priority (P1 before P4, None last), changed_at DESC, id ASC
    def sort_key(t: Ticket):
        prio = t.priority if t.priority is not None else 99
        changed = t.changed_at.timestamp() if t.changed_at else 0.0
        tid = int(t.external_id.split(':')[-1]) if t.external_id.split(':')[-1].isdigit() else 0
        return (not t.customer_classified, prio, -changed, tid)

    filtered = sorted(filtered, key=sort_key)

    total_count = len(filtered)
    page = max(1, page)
    page_size = max(5, min(100, page_size))
    offset = (page - 1) * page_size
    page_items = filtered[offset:offset + page_size]

    return {
        'total': total_count,
        'page': page,
        'page_size': page_size,
        'total_pages': (total_count + page_size - 1) // page_size if total_count > 0 else 1,
        'items': [
            {
                'id': t.external_id.split(':')[-1],
                'external_id': t.external_id,
                'title': t.title,
                'type': t.work_item_type or t.kind.capitalize(),
                'state': t.source_state or t.state.capitalize(),
                'state_category': t.state,
                'priority': t.priority,
                'assigned_to': t.assigned_to or 'Unassigned',
                'area_path': t.area_path,
                'iteration_path': t.iteration_path,
                'created_at': t.created_at.isoformat() if t.created_at else None,
                'changed_at': t.changed_at.isoformat() if t.changed_at else None,
                'story_points': t.story_points,
                'parent_id': t.parent_id,
                'board_column': t.board_column,
                'board_lane': t.board_lane,
                'tags': t.tags,
                'customer_classified': t.customer_classified,
                'customer_name': t.customer_name,
                'url': t.url
            }
            for t in page_items
        ]
    }


async def fetch_live_catalog(
    stream_id: str,
    token: str,
    search: str = '',
    page: int = 1,
    page_size: int = 25,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Query Azure DevOps live catalog outside weekly KPI calculations."""
    project = PROJECTS[stream_id]
    base = project_wit_base(stream_id)
    clean_search = search.replace("'", "''")
    search_clause = f" AND [System.Title] CONTAINS '{clean_search}'" if search else ""
    wiql_query = f"SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project{search_clause} ORDER BY [System.ChangedDate] DESC"

    async with AzureHttpClient(timeout=20, transport=transport, token=token) as client:
        try:
            resp = await client.post(f"{base}/wiql", params={'$top': 200}, json={'query': wiql_query})
        except httpx.HTTPError:
            raise HTTPException(502, 'Azure could not be reached.')

        if resp.status_code != 200:
            raise HTTPException(502, f'Azure WIQL failed (HTTP {resp.status_code}).')

        try:
            rows = azure_object(resp).get('workItems', [])
        except ValueError:
            raise HTTPException(502, 'Azure catalog returned an invalid response.') from None
        ids = [r['id'] for r in rows]
        total = len(ids)
        offset = (page - 1) * page_size
        page_ids = ids[offset:offset + page_size]

        if not page_ids:
            return {
                'scope': 'live_azure_catalog',
                'is_weekly_kpi': False,
                'freshness': datetime.now(timezone.utc).isoformat(),
                'total': total,
                'page': page,
                'page_size': page_size,
                'items': []
            }

        try:
            batch_resp = await client.post(f"{base}/workitemsbatch", json={
                'ids': page_ids,
                'fields': ['System.Id', 'System.Title', 'System.WorkItemType', 'System.State', 'System.AssignedTo', 'System.ChangedDate', 'Microsoft.VSTS.Common.Priority', 'System.IterationPath']
            })
        except httpx.HTTPError:
            raise HTTPException(502, 'Azure could not be reached.')
        if batch_resp.status_code != 200:
            raise HTTPException(502, 'Azure batch read failed.')

        items = []
        try:
            work_items = azure_object(batch_resp).get('value', [])
        except ValueError:
            raise HTTPException(502, 'Azure batch returned an invalid response.') from None
        for it in work_items:
            f = it.get('fields', {})
            assigned = f.get('System.AssignedTo')
            assigned_name = assigned.get('displayName') if isinstance(assigned, dict) else (str(assigned) if assigned else 'Unassigned')
            items.append({
                'id': it['id'],
                'title': f.get('System.Title', ''),
                'type': f.get('System.WorkItemType', 'Task'),
                'state': f.get('System.State', 'Unknown'),
                'assigned_to': assigned_name,
                'changed_at': f.get('System.ChangedDate'),
                'priority': f.get('Microsoft.VSTS.Common.Priority'),
                'iteration': f.get('System.IterationPath'),
                'url': f"{project['url']}/_workitems/edit/{it['id']}"
            })

        return {
            'scope': 'live_azure_catalog',
            'is_weekly_kpi': False,
            'freshness': datetime.now(timezone.utc).isoformat(),
            'total': total,
            'page': page,
            'page_size': page_size,
            'items': items
        }
