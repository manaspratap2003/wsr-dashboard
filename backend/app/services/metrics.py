from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from ..schemas import PullBatch

CT_METRIC = 'ct'


def window(period: str, timezone: str):
    end = datetime.combine(date.fromisoformat(period) + timedelta(days=1), time.min, ZoneInfo(timezone))
    return end - timedelta(days=7), end


def ratio(numerator, denominator):
    return round(numerator / denominator * 100, 1) if denominator else None


def unresolved_at(ticket, cutoff):
    return ticket.state != 'cancelled' and ticket.created_at < cutoff and (
        ticket.closed_at is None or ticket.closed_at >= cutoff
    )


def aggregate(batches: list[tuple[str, PullBatch]], period: str, timezone: str, *, cutoff=None):
    start, end = window(period, timezone)
    end_at = min(end, cutoff) if cutoff else end
    # A canonical ID is an explicit cross-system link supplied by an adapter.
    tickets = {}
    for source, batch in batches:
        for ticket in batch.tickets:
            key = ticket.canonical_id or f'{source}:{ticket.external_id}'
            if key in tickets and tickets[key].model_dump(mode='json') != ticket.model_dump(mode='json'):
                # Choose one documented source order; preserve both snapshots as evidence.
                continue
            tickets[key] = ticket
    records = list(tickets.values())
    eligible = [ticket for ticket in records if ticket.state != 'cancelled']
    completed = [ticket for ticket in eligible if ticket.closed_at and start <= ticket.closed_at < end_at]
    prior = [ticket for ticket in eligible if ticket.closed_at and start - timedelta(days=7) <= ticket.closed_at < start]
    opened = [ticket for ticket in eligible if start <= ticket.created_at < end_at]
    backlog = [ticket for ticket in eligible if unresolved_at(ticket, end_at)]
    cycles = [(ticket.closed_at - ticket.started_at).total_seconds() / 86400 for ticket in eligible if ticket.started_at and ticket.closed_at and end - timedelta(days=30) <= ticket.closed_at < end_at]
    prior_cycles = [(ticket.closed_at - ticket.started_at).total_seconds() / 86400 for ticket in eligible if ticket.started_at and ticket.closed_at and end - timedelta(days=37) <= ticket.closed_at < start]
    quality = [
        quality for _, batch in batches
        for quality in ([batch.quality] if batch.quality else batch.quality_by_workstream.values())
    ]
    capacity = [batch.capacity for _, batch in batches if batch.capacity]
    capabilities = {capability for _, batch in batches for capability in batch.capabilities}
    effort = [entry for _, batch in batches for entry in batch.effort if start.date() <= entry.date < end.date()]
    hours = Counter()
    for entry in effort:
        hours[entry.activity] += entry.hours
    total_hours = sum(hours.values())
    rework = sum(value for activity, value in hours.items() if activity.lower() == 'rework')
    incidents = [ticket for ticket in eligible if ticket.kind == 'incident' and ticket.client_visible and ticket.severity in {1, 2} and start <= ticket.created_at < end_at]
    active = [ticket for ticket in completed if ticket.active_seconds is not None and ticket.started_at]
    elapsed = sum((ticket.closed_at - ticket.started_at).total_seconds() for ticket in active)
    ct = ratio(sum(q.caught for q in quality), sum(q.caught + q.escaped for q in quality)) if quality else None
    metric = {
        CT_METRIC: ct,
        'closed': len(completed) if 'tickets' in capabilities else None,
        'delta': len(completed) - len(prior) if 'tickets' in capabilities else None,
        'open': len(backlog) if 'tickets' in capabilities else None,
        'opened': len(opened) if 'tickets' in capabilities else None,
        'cycle': round(median(cycles), 1) if cycles else None,
        'cycleDelta': round(median(prior_cycles) - median(cycles), 1) if cycles and prior_cycles else None,
        'regression': ct,
        'regressionDelta': None,
        'incidents': len(incidents) if 'incidents' in capabilities else None,
        'incidentDelta': None,
        'flow': ratio(sum(ticket.active_seconds for ticket in active), elapsed),
        'rework': ratio(rework, total_hours),
        'utilisation': ratio(sum(c.worked_hours for c in capacity), sum(c.available_hours for c in capacity)) if capacity else None,
        'cases': sum(q.cases for q in quality) if quality else None,
        'automated': ratio(sum(q.automated_cases for q in quality), sum(q.cases for q in quality)) if quality else None,
        'flaky': ratio(sum(q.flaky_runs for q in quality), sum(q.total_runs for q in quality)) if quality else None,
        'contractor': ratio(sum(c.contractors for c in capacity), sum(c.onboarded for c in capacity)) if capacity else None,
        'attrition': sum(c.attrition for c in capacity) if capacity else None,
    }
    stream_counts = {identity: {'open': 0, 'closed': 0} for _, batch in batches for identity in [*batch.covered_workstreams, *batch.stale_workstreams]}
    for ticket in records:
        stream_counts.setdefault(ticket.workstream_id, {'open': 0, 'closed': 0})
    for ticket in backlog:
        stream_counts[ticket.workstream_id]['open'] += 1
    for ticket in completed:
        stream_counts[ticket.workstream_id]['closed'] += 1
    series = []
    for offset in range(5, -1, -1):
        week_end = end - timedelta(days=7 * offset)
        week_start = week_end - timedelta(days=7)
        observed_end = min(week_end, end_at)
        series.append({'week': (week_end - timedelta(days=1)).strftime('%b %-d'), 'opened': sum(week_start <= t.created_at < observed_end for t in eligible), 'closed': sum(bool(t.closed_at and week_start <= t.closed_at < observed_end) for t in eligible)})
    backlog_ids = {id(ticket) for ticket in backlog}
    clients = defaultdict(lambda: {'raised': 0, 'open': 0, 'breaches': 0})
    for ticket in records:
        if not ticket.client:
            continue
        row = clients[ticket.client]
        row['raised'] += int(start <= ticket.created_at < end)
        row['open'] += int(id(ticket) in backlog_ids)
        row['breaches'] += int(ticket.sla_breached and id(ticket) in backlog_ids)
    releases = defaultdict(lambda: [0, 0, 0, 0])
    for ticket in records:
        if ticket.production and ticket.kind == 'defect' and ticket.release and ticket.severity:
            releases[ticket.release][ticket.severity - 1] += 1
    return {
        'kind': 'live', 'metrics': metric, 'weeklyData': series, 'workstreamMetrics': stream_counts,
        'qualityTotals': {key: sum(getattr(q, key) for q in quality) for key in ('caught', 'escaped', 'automated_cases')} if quality else {},
        'tables': {
            'effort': [[activity, f'{value:g}', f'{ratio(value, total_hours)}%' if total_hours else '—'] for activity, value in hours.items()],
            'clients': [[client, str(row['raised']), str(row['open']), str(row['breaches'])] for client, row in sorted(clients.items(), key=lambda item: item[1]['open'], reverse=True)],
            'releases': [[release, *[str(value) for value in values]] for release, values in sorted(releases.items())[-3:]],
        },
    }
