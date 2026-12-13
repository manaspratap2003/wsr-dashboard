"""Project-level presentation and dashboard data derived from saved Azure snapshots and WSR specifications."""
from sqlalchemy import select
from ..models import SourceConnection
from ..schemas import PullBatch
from .metrics import aggregate, window
from .customer_rules import apply_classification, get_rule_for_project, parse_rule
from .azure_snapshot import SnapshotCache, saved_azure_snapshot
from .report_matrices import customer_ticket_matrix, regression_row
from .story_board import compute_board_analysis, delivery_pulse
from .azure_accounts import PROJECTS
from .wsr_data import PROJECT_WSR_MAP


_reports = SnapshotCache(4)


def project_reports(db, period, timezone_name, dataset, settings=None):
    snapshot, batch = saved_azure_snapshot(db, period)
    source_version = db.scalar(select(SourceConnection.version).where(SourceConnection.id == 'ado'))
    rules = tuple(get_rule_for_project(settings, identity) for identity in PROJECTS)
    key = (db.get_bind(), snapshot, source_version, period, timezone_name, dataset.get('kind'), rules)
    if snapshot and dataset.get('kind') == 'live':
        cached = _reports.get(key)
        if cached is not None:
            return cached
    reports = build_project_reports(period, timezone_name, dataset, settings, snapshot, batch, source_version)
    if snapshot and dataset.get('kind') == 'live':
        _reports.set(key, reports)
    return reports


def build_project_reports(period, timezone_name, dataset, settings, snapshot, batch, source_version):
    reports = []

    window_start, window_end = window(period, timezone_name)
    cutoff = min(batch.snapshot_cutoff or window_end, window_end) if batch else window_end

    for identity in ['df', 'mb']:
        project = PROJECTS[identity]
        wsr_base = PROJECT_WSR_MAP.get(identity, {})
        rows = [ticket for ticket in batch.tickets if ticket.workstream_id == identity] if batch else []
        covered = bool(batch and (identity in batch.covered_workstreams or identity in batch.stale_workstreams or rows))
        warnings = []
        quality = batch.quality_by_workstream.get(identity) if batch else None
        if quality is None and batch and batch.covered_workstreams == [identity] and not batch.stale_workstreams:
            quality = batch.quality
        
        # Build weekly updated vs non-updated items
        if covered:
            updated_tickets = []
            non_updated_tickets = []
            for t in rows:
                tid = t.external_id.split(':')[-1]
                t_item = {
                    'id': tid,
                    'title': t.title,
                    'type': t.work_item_type or t.kind.capitalize(),
                    'state': t.source_state or t.state.capitalize(),
                    'priority': t.priority or 2,
                    'assigned_to': t.assigned_to or 'Unassigned',
                    'changed_at': t.changed_at.isoformat() if t.changed_at else (t.created_at.isoformat() if t.created_at else None),
                    'iteration': t.iteration_path or 'Default Iteration',
                    'url': t.url or f"{project['url']}/_workitems/edit/{tid}"
                }
                if t.changed_at and window_start <= t.changed_at <= cutoff:
                    updated_tickets.append(t_item)
                elif t.state in ('open', 'active', 'waiting'):
                    non_updated_tickets.append(t_item)
            weekly_items = {
                'updated': updated_tickets,
                'non_updated': non_updated_tickets,
                'total_updated': len(updated_tickets),
                'total_non_updated': len(non_updated_tickets)
            }
        else:
            sample_items = wsr_base.get('sample_work_items', {}) if dataset.get('kind') == 'sample' else {}
            weekly_items = {
                'updated': sample_items.get('updated', []),
                'non_updated': sample_items.get('non_updated', []),
                'total_updated': len(sample_items.get('updated', [])),
                'total_non_updated': len(sample_items.get('non_updated', []))
            }

        if covered:
            scoped = PullBatch(
                complete=True, capabilities=['tickets'] + (['incidents'] if 'incidents' in batch.capabilities else []),
                covered_workstreams=[identity], tickets=rows, quality=quality,
            )
            result = aggregate([('ado', scoped)], period, timezone_name, cutoff=cutoff)
            stale = identity in batch.stale_workstreams or snapshot.source_version != source_version
            missing = sum(ticket.state == 'completed' and ticket.started_at is None for ticket in rows)
            unknown = sum(ticket.state == 'unknown' for ticket in rows)
            if stale:
                warnings.append('These saved project records are stale. Pull this project again before sharing.')
            if missing:
                warnings.append(f'{missing} completed records have no verifiable start date and do not contribute to cycle time.')
            if unknown:
                warnings.append(f'{unknown} records use retired workflow states and remain in unresolved backlog.')
            if rows and not any(t.changed_at for t in rows):
                warnings.append('This older snapshot lacks work-item change and assignment telemetry. Pull the project again to populate activity, estimates, and prioritization.')
            if not warnings:
                warnings.append('No lifecycle data warnings were found in the saved project snapshot.')
            kind = 'live'
        else:
            counts = dataset.get('workstreamMetrics', {}).get(identity, {}) if dataset.get('kind') == 'sample' else {}
            result = {'metrics': {'closed': counts.get('closed'), 'open': counts.get('open'), 'opened': None, 'cycle': None}, 'weeklyData': []}
            kind = 'sample' if dataset.get('kind') == 'sample' else 'empty'
            warnings = ['Project history is unavailable in sample data.' if kind == 'sample' else 'No saved Azure data is available for this project and reporting week.']
        
        # Merge live metrics with WSR scorecard only for sample periods
        if kind == 'sample':
            delivery_metrics = dict(wsr_base.get('delivery_metrics', {}))
            wsr_payload = {
                **wsr_base,
                'is_sample_wsr': True,
                'delivery_metrics': delivery_metrics,
                'weekly_items': weekly_items,
            }
        else:
            wsr_payload = {
                'id': identity,
                'name': project['name'],
                'short': wsr_base.get('short', identity.upper()),
                'organization': project['organization'],
                'project': project['project'],
                'url': project['url'],
                'owner': wsr_base.get('owner', ''),
                'period': period,
                'is_sample_wsr': False,
                'delivery_metrics': {
                    'cycle_time_days': result['metrics'].get('cycle'),
                    'cycle_time_label': 'Started to Completed · 30-day window',
                },
                'weekly_items': weekly_items,
            }

        customer_rule = get_rule_for_project(settings, identity) if settings else None
        classified = apply_classification(rows, customer_rule) if settings else rows
        columns = sorted({t.board_column for t in rows if t.board_column})
        board_meta = {'columns': [{'id': column, 'name': column} for column in columns]}
        analysis = compute_board_analysis(classified, board_meta, cutoff) if covered else None
        if analysis:
            # Export consumes aggregates. Item drilldowns remain in the Story Board API.
            for key in ('inactive_7d_items', 'inactive_14d_items'):
                analysis.pop(key)
            for key in ('column_distribution', 'estimates_by_iteration', 'workload_by_assignee'):
                for row in analysis[key]:
                    row.pop('item_ids', None)

        pulse = delivery_pulse(classified, period, timezone_name, cutoff) if covered else None
        sample = wsr_base if kind == 'sample' else {}
        customer = customer_ticket_matrix(
            classified, sample, window_start, cutoff, classified=bool(covered and parse_rule(customer_rule)),
            client_telemetry=bool(covered and 'clients' in batch.capabilities),
        )
        if pulse:
            pulse['customer_open'] = customer['customerOpen']
        suite = sample.get('delivery_metrics', {}).get('regression_suite', {})
        validation = sample.get('delivery_metrics', {}).get('release_validation_time', {})
        execution = f"{suite['total_hours']} h" if 'total_hours' in suite else validation.get('automated_pipeline')
        regression = regression_row(project['name'], kind, result['metrics'], result.get('qualityTotals', {}), execution=execution)
        delivery = {
            'opened': result['metrics'].get('opened'),
            'completed': result['metrics'].get('closed'),
            'updated': pulse['updated'] if pulse else None,
            'backlog': result['metrics'].get('open'),
            'cycleDays': wsr_payload['delivery_metrics'].get('cycle_time_days'),
            'velocity': wsr_payload['delivery_metrics'].get('average_velocity'),
        }

        reports.append({
            'id': identity,
            'name': project['name'],
            'project': project['project'],
            'organization': project['organization'],
            'url': project['url'],
            'dataKind': kind,
            'metrics': result['metrics'],
            'weeklyData': result['weeklyData'],
            'warnings': warnings,
            'analysis': analysis,
            'customerTickets': customer,
            'deliveryScorecard': delivery,
            'regression': regression,
            'pulse': pulse,
            'savedAt': snapshot.pulled_at if covered else None,
            'wsr': wsr_payload
        })
    return reports
