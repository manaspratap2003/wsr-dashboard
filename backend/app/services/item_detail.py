"""On-demand Azure work item details using signed-in user's PAT.

Security:
  - Validates `System.TeamProject` against server allowlist before exposing data.
  - Reuses fixed Azure destinations and private credentials.
  - Sanitizes links and handles unavailable sections individually.
"""
import logging
from typing import Any, Dict, List, Optional
import httpx
from fastapi import HTTPException

from ..connectors.azure_http import AzureHttpClient, azure_object, azure_status
from .azure_accounts import PROJECTS, project_wit_base
from .html_sanitize import sanitize_html


async def fetch_item_detail(
    stream_id: str,
    item_id: int,
    token: str,
    transport: Optional[httpx.AsyncBaseTransport] = None
) -> Dict[str, Any]:
    """Fetch full on-demand detail for a work item."""
    if stream_id not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')

    if not token or not token.strip():
        raise HTTPException(401, 'Save your Azure PAT for this project first.')

    project = PROJECTS[stream_id]
    org = project['organization']
    proj_name = project['project']
    base_wit = project_wit_base(stream_id)

    async with AzureHttpClient(timeout=6, transport=transport, token=token) as client:
        # 1. Fetch core work item with all fields and relations
        item_url = f"{base_wit}/workitems/{item_id}?$expand=all"
        try:
            resp = await client.get(item_url)
        except httpx.HTTPError:
            raise HTTPException(502, 'Azure could not be reached. Check network connection.')

        status = azure_status(resp)
        if status == 403:
            raise HTTPException(403, 'Azure access denied. Check your PAT permissions (Work Items Read).')
        if status == 404:
            raise HTTPException(404, f'Work item #{item_id} not found in Azure.')
        if status != 200:
            raise HTTPException(502, f'Azure request failed (HTTP {resp.status_code}).')

        try:
            data = azure_object(resp)
        except ValueError:
            raise HTTPException(502, 'Azure returned invalid work item details.') from None
        fields = data.get('fields', {})

        # Security check: verify project isolation!
        item_project = fields.get('System.TeamProject', '')
        if item_project.casefold() != proj_name.casefold():
            raise HTTPException(403, 'Access denied: Work item does not belong to the selected project.')

        # Extract fields
        kind = fields.get('System.WorkItemType', 'Task')
        title = fields.get('System.Title', '')
        state = fields.get('System.State', 'Unknown')
        reason = fields.get('System.Reason')
        area = fields.get('System.AreaPath')
        iteration = fields.get('System.IterationPath')
        created_at = fields.get('System.CreatedDate')
        changed_at = fields.get('System.ChangedDate')

        assigned_raw = fields.get('System.AssignedTo')
        assigned_name = assigned_raw.get('displayName') if isinstance(assigned_raw, dict) else (str(assigned_raw) if assigned_raw else 'Unassigned')
        assigned_email = assigned_raw.get('uniqueName') if isinstance(assigned_raw, dict) else None

        created_by_raw = fields.get('System.CreatedBy')
        created_by = created_by_raw.get('displayName') if isinstance(created_by_raw, dict) else (str(created_by_raw) if created_by_raw else None)

        changed_by_raw = fields.get('System.ChangedBy')
        changed_by = changed_by_raw.get('displayName') if isinstance(changed_by_raw, dict) else (str(changed_by_raw) if changed_by_raw else None)

        priority = fields.get('Microsoft.VSTS.Common.Priority')
        severity = fields.get('Microsoft.VSTS.Common.Severity')
        story_points = fields.get('Microsoft.VSTS.Scheduling.StoryPoints') or fields.get('Microsoft.VSTS.Scheduling.Effort') or fields.get('Microsoft.VSTS.Scheduling.Size')

        # Rich text fields
        description = sanitize_html(fields.get('System.Description') or '')
        acceptance_criteria = sanitize_html(fields.get('Microsoft.VSTS.Common.AcceptanceCriteria') or fields.get('Microsoft.VSTS.TCM.ReproSteps') or '')

        # Tags
        raw_tags = fields.get('System.Tags', '')
        tags = [t.strip() for t in raw_tags.split(';') if t.strip()] if isinstance(raw_tags, str) else []

        # Board placement
        board_column = fields.get('System.BoardColumn')
        board_lane = fields.get('System.BoardLane')
        board_done = fields.get('System.BoardColumnDone')

        # Relations (links and attachments)
        relations: List[Dict[str, Any]] = []
        for rel in data.get('relations', []):
            rel_type = rel.get('rel', '')
            rel_url = rel.get('url', '')
            attributes = rel.get('attributes', {})
            rel_name = attributes.get('name') or rel_type.split('.')[-1]
            rel_id = rel_url.split('/')[-1] if '/workItems/' in rel_url else None
            relations.append({
                'rel': rel_type,
                'name': rel_name,
                'url': rel_url,
                'target_id': rel_id,
                'comment': attributes.get('comment'),
                'is_work_item': bool(rel_id and rel_id.isdigit()),
            })

        # 2. Fetch Comments / Discussion (paginated, non-blocking)
        comments: List[Dict[str, Any]] = []
        try:
            comm_url = f"{base_wit}/workitems/{item_id}/comments"
            comm_resp = await client.get(comm_url, params={'api-version': '7.1-preview.3', '$top': 30})
            if comm_resp.status_code == 200:
                raw_comments = azure_object(comm_resp).get('comments', [])
                for c in raw_comments:
                    author_raw = c.get('createdBy', {})
                    comments.append({
                        'id': c.get('id'),
                        'text': sanitize_html(c.get('text', '')),
                        'author': author_raw.get('displayName') if isinstance(author_raw, dict) else str(author_raw),
                        'created_at': c.get('createdDate')
                    })
        except (httpx.HTTPError, AttributeError, TypeError, ValueError) as error:
            logging.getLogger(__name__).warning('Azure item section unavailable for %s: %s', stream_id, type(error).__name__)

        # 3. Fetch Revisions / History (paginated, non-blocking)
        history: List[Dict[str, Any]] = []
        try:
            rev_url = f"{base_wit}/workitems/{item_id}/revisions"
            rev_resp = await client.get(rev_url, params={'api-version': '7.1', '$top': 50})
            if rev_resp.status_code == 200:
                raw_revisions = azure_object(rev_resp).get('value', [])
                for rev in reversed(raw_revisions):
                    rf = rev.get('fields', {})
                    rev_author = rf.get('System.ChangedBy')
                    author_name = rev_author.get('displayName') if isinstance(rev_author, dict) else (str(rev_author) if rev_author else None)
                    history.append({
                        'rev': rev.get('rev'),
                        'changed_date': rf.get('System.ChangedDate'),
                        'changed_by': author_name,
                        'state': rf.get('System.State'),
                        'reason': rf.get('System.Reason'),
                        'comment': rf.get('System.History')
                    })
        except (httpx.HTTPError, AttributeError, TypeError, ValueError) as error:
            logging.getLogger(__name__).warning('Azure item section unavailable for %s: %s', stream_id, type(error).__name__)

        return {
            'id': item_id,
            'title': title,
            'work_item_type': kind,
            'state': state,
            'reason': reason,
            'area_path': area,
            'iteration_path': iteration,
            'created_at': created_at,
            'created_by': created_by,
            'changed_at': changed_at,
            'changed_by': changed_by,
            'assigned_to': assigned_name,
            'assigned_email': assigned_email,
            'priority': priority,
            'severity': severity,
            'story_points': story_points,
            'description': description,
            'acceptance_criteria': acceptance_criteria,
            'tags': tags,
            'board_column': board_column,
            'board_lane': board_lane,
            'board_done': board_done,
            'url': f"{project['url']}/_workitems/edit/{item_id}",
            'project_name': proj_name,
            'organization': org,
            'relations': relations,
            'comments': comments,
            'history': history,
            'fetched_at': 'live'
        }
