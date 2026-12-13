"""Azure Boards resolver for team, board columns, WIP limits, and swimlanes.

Queries Azure DevOps Boards REST APIs:
  - Teams: /_apis/projects/{project}/teams?api-version=7.1
  - Boards: /{project}/{team}/_apis/work/boards?api-version=7.1
  - Board Details: /{project}/{team}/_apis/work/boards/{board}?api-version=7.1

When metadata cannot be resolved or is unavailable, provides labeled
state-based fallback grouping while keeping raw workflow states visible.
"""
import hashlib
import logging
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import httpx

from ..connectors.azure_http import AzureHttpClient, azure_object
from .azure_accounts import PROJECTS

# In-memory board cache with 10-minute TTL: (stream_id, token_digest) -> (expires_at, board_data)
_BOARD_CACHE: Dict[tuple[str, str, str, str], tuple[float, Dict[str, Any]]] = {}
_BOARD_CACHE_MAX = 128

FALLBACK_COLUMNS = [
    {'id': 'open', 'name': 'Proposed / New', 'wip_limit': 0, 'column_type': 'incoming', 'category': 'open', 'state_mappings': {}},
    {'id': 'active', 'name': 'Active / In Progress', 'wip_limit': 0, 'column_type': 'inProgress', 'category': 'active', 'state_mappings': {}},
    {'id': 'waiting', 'name': 'In Review / Waiting', 'wip_limit': 0, 'column_type': 'inProgress', 'category': 'waiting', 'state_mappings': {}},
    {'id': 'completed', 'name': 'Resolved / Closed', 'wip_limit': 0, 'column_type': 'outgoing', 'category': 'completed', 'state_mappings': {}},
]

FALLBACK_SWIMLANES = [
    {'id': 'default', 'name': 'Default Lane'}
]


def state_based_fallback(reason: str = "Board metadata not configured or unreachable; using state-based grouping.") -> Dict[str, Any]:
    return {
        'resolved': False,
        'source': 'state_based_fallback',
        'fallback_reason': reason,
        'team': 'Default Team',
        'board': 'Workflow States',
        'columns': FALLBACK_COLUMNS,
        'swimlanes': FALLBACK_SWIMLANES,
    }


async def resolve_project_board(
    stream_id: str,
    token: Optional[str],
    settings: Any,
    transport: Optional[httpx.AsyncBaseTransport] = None,
    force_refresh: bool = False
) -> Dict[str, Any]:
    """Resolve board columns, WIP limits, and swimlanes for a project."""
    if stream_id not in PROJECTS:
        return state_based_fallback('Invalid project key.')

    if not token or not token.strip():
        return state_based_fallback('Azure Personal Access Token (PAT) not configured.')

    team_override = getattr(settings, f'azure_{stream_id}_team', '').strip()
    board_override = getattr(settings, f'azure_{stream_id}_board', '').strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()[:16]
    cache_key = (stream_id, token_hash, team_override, board_override)
    now = time.monotonic()
    for expired_key in [k for k, (exp, _) in _BOARD_CACHE.items() if now >= exp]:
        _BOARD_CACHE.pop(expired_key, None)
    if not force_refresh and cache_key in _BOARD_CACHE:
        _, cached = _BOARD_CACHE[cache_key]
        return cached
    def remember(data, ttl):
        if cache_key not in _BOARD_CACHE and len(_BOARD_CACHE) >= _BOARD_CACHE_MAX:
            oldest = min(_BOARD_CACHE, key=lambda key: _BOARD_CACHE[key][0])
            _BOARD_CACHE.pop(oldest)
        _BOARD_CACHE[cache_key] = (time.monotonic() + ttl, data)
        return data

    project_meta = PROJECTS[stream_id]
    org = project_meta['organization']
    proj_name = project_meta['project']

    try:
        async with AzureHttpClient(timeout=4, transport=transport, token=token) as client:
            # 1. Resolve Team
            selected_team = team_override
            if not selected_team:
                teams_url = f"https://dev.azure.com/{org}/_apis/projects/{quote(proj_name, safe='')}/teams"
                resp = await client.get(teams_url, params={'$top': 100})
                if resp.status_code == 200:
                    team_list = azure_object(resp).get('value', [])
                    if team_list:
                        # Match default project team (e.g. "SGSCO.Dragonfly Team") or first
                        default_match = next((t['name'] for t in team_list if proj_name.lower() in t['name'].lower()), None)
                        selected_team = default_match or team_list[0]['name']

            if not selected_team:
                fallback = state_based_fallback(f"No Azure team found for {proj_name}.")
                return remember(fallback, 120)

            # 2. Resolve Board
            selected_board = board_override
            boards_url = f"https://dev.azure.com/{org}/{quote(proj_name, safe='')}/{quote(selected_team, safe='')}/_apis/work/boards"
            resp = await client.get(boards_url)
            if resp.status_code == 200:
                board_list = azure_object(resp).get('value', [])
                if board_list:
                    if not selected_board:
                        # Look for "Stories" or "Backlog items" or first
                        story_match = next((b['name'] for b in board_list if any(term in b['name'].lower() for term in ('stories', 'backlog', 'kanban'))), None)
                        selected_board = story_match or board_list[0]['name']
                elif not selected_board:
                    fallback = state_based_fallback(f"No boards configured for team '{selected_team}'.")
                    return remember(fallback, 120)
            elif not selected_board:
                fallback = state_based_fallback(f"Azure Boards API returned HTTP {resp.status_code} for team '{selected_team}'.")
                return remember(fallback, 120)

            # 3. Fetch Board Details (columns, WIP limits, swimlanes)
            detail_url = f"https://dev.azure.com/{org}/{quote(proj_name, safe='')}/{quote(selected_team, safe='')}/_apis/work/boards/{quote(selected_board, safe='')}"
            resp = await client.get(detail_url)
            if resp.status_code != 200:
                fallback = state_based_fallback(f"Could not load board '{selected_board}' (HTTP {resp.status_code}).")
                return remember(fallback, 120)

            data = azure_object(resp)
            raw_columns = data.get('columns', [])
            raw_rows = data.get('rows', [])

            if not raw_columns:
                fallback = state_based_fallback(f"Board '{selected_board}' has no columns defined.")
                return remember(fallback, 120)

            columns: List[Dict[str, Any]] = []
            for col in raw_columns:
                columns.append({
                    'id': str(col.get('id', col.get('name'))),
                    'name': col.get('name', 'Unnamed'),
                    'wip_limit': int(col.get('itemLimit') or 0),
                    'column_type': col.get('columnType', 'inProgress'),
                    'is_split': bool(col.get('isSplit', False)),
                    'state_mappings': col.get('stateMappings', {})
                })

            swimlanes: List[Dict[str, Any]] = []
            for row in raw_rows:
                swimlanes.append({
                    'id': str(row.get('id', row.get('name'))),
                    'name': row.get('name') or 'Default Lane',
                    'color': row.get('color')
                })
            if not swimlanes:
                swimlanes = FALLBACK_SWIMLANES

            result = {
                'resolved': True,
                'source': 'azure_boards_api',
                'team': selected_team,
                'board': selected_board,
                'columns': columns,
                'swimlanes': swimlanes,
            }
            return remember(result, 600)

    except (httpx.HTTPError, AttributeError, KeyError, TypeError, ValueError) as error:
        logging.getLogger(__name__).warning('Azure board metadata failed for %s: %s', stream_id, type(error).__name__)
        fallback = state_based_fallback("Azure Boards metadata is unavailable.")
        return remember(fallback, 120)
