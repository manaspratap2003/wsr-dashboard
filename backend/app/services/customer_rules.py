"""Customer ticket classification rules and precedence engine.

Configurable per project by:
  - exact tag: `tag:<TagName>` (e.g., `tag:Customer`, `tag:Client`)
  - exact work item type: `type:<WorkItemType>` (e.g., `type:Customer Issue`, `type:Service Request`)
  - area-path prefix: `area:<AreaPathPrefix>` (e.g., `area:SGSCO.Dragonfly\\Client`)

Precedence:
  1. Exact tag match
  2. Exact type match
  3. Prefix area-path match

If unset or unverified, classification is disabled and the UI displays:
"Customer ticket classification needs configuration".
"""
from typing import Tuple, Optional, List
from ..schemas import Ticket


def parse_rule(rule_str: Optional[str]) -> Optional[Tuple[str, str]]:
    """Parse rule into (kind, pattern). Returns None if unset or invalid format."""
    if not rule_str or not rule_str.strip():
        return None
    trimmed = rule_str.strip()
    if ':' not in trimmed:
        return None
    kind, pattern = trimmed.split(':', 1)
    kind_clean = kind.strip().lower()
    pattern_clean = pattern.strip()
    if kind_clean in {'tag', 'type', 'area'} and pattern_clean:
        return (kind_clean, pattern_clean)
    return None


def get_rule_for_project(settings, stream_id: str) -> Optional[str]:
    """Retrieve raw customer classification rule from settings for project."""
    if stream_id == 'df':
        val = getattr(settings, 'azure_df_customer_rule', '')
    elif stream_id == 'mb':
        val = getattr(settings, 'azure_mb_customer_rule', '')
    else:
        val = ''
    return val.strip() if val and val.strip() else None


def classify_ticket(ticket: Ticket, rule: Optional[Tuple[str, str]]) -> Tuple[bool, Optional[str]]:
    """Apply parsed rule to ticket.

    Returns:
        (is_customer, customer_label_or_group)
    """
    if not rule:
        return False, None

    kind, pattern = rule
    pattern_fold = pattern.casefold()

    if kind == 'tag':
        for tag in ticket.tags:
            if tag.strip().casefold() == pattern_fold:
                return True, tag.strip()
        return False, None

    elif kind == 'type':
        if ticket.work_item_type and ticket.work_item_type.strip().casefold() == pattern_fold:
            return True, ticket.work_item_type.strip()
        return False, None

    elif kind == 'area':
        if ticket.area_path and ticket.area_path.casefold().startswith(pattern_fold):
            return True, ticket.area_path.strip()
        return False, None

    return False, None


def apply_classification(tickets: List[Ticket], rule_str: Optional[str]) -> List[Ticket]:
    """Enrich tickets with customer classification flags."""
    rule = parse_rule(rule_str)
    if not rule:
        return [
            t.model_copy(update={'customer_classified': False, 'customer_name': None})
            if t.customer_classified or t.customer_name is not None else t
            for t in tickets
        ]
    classified = []
    for t in tickets:
        is_cust, cust_name = classify_ticket(t, rule)
        if is_cust:
            classified.append(t.model_copy(update={'customer_classified': True, 'customer_name': cust_name}))
        elif t.customer_classified or t.customer_name is not None:
            classified.append(t.model_copy(update={'customer_classified': False, 'customer_name': None}))
        else:
            classified.append(t)
    return classified
