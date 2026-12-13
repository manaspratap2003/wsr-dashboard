from datetime import date


def build_slides(workspace: dict):
    metrics = workspace['metrics']
    kind = workspace['dataKind']
    try:
        period = date.fromisoformat(workspace['period']).strftime('%-d %B %Y')
    except (ValueError, KeyError):
        period = str(workspace.get('period', ''))
    tables = workspace.get('tables', {})

    def value(key, suffix=''):
        item = metrics.get(key)
        return f'{item:g}{suffix}' if item is not None else '—'

    def metric(label, key, detail, suffix=''):
        return {'label': label, 'value': value(key, suffix), 'detail': detail if metrics.get(key) is not None else 'Awaiting source data'}

    def table(title, subtitle, headers, rows):
        if not rows:
            return {'title': title, 'subtitle': subtitle, 'kind': 'text', 'paragraphs': ['No source data is available for this section yet.']}
        return {'title': title, 'subtitle': subtitle, 'kind': 'table', 'headers': headers, 'rows': rows[:14]}

    def cell(value, suffix=''):
        return f'{value}{suffix}' if value is not None else '—'

    scope = 'Sample data' if kind == 'sample' else 'Saved source data' if kind == 'live' else 'Awaiting first data pull'
    
    speaker_notes_map = workspace.get('speakerNotes', {}) or {}
    approved_takeaways_map = workspace.get('approvedTakeaways', {}) or {}

    def with_notes(slide_data, slide_id, default_note=''):
        note = speaker_notes_map.get(slide_id) or default_note
        takeaways = approved_takeaways_map.get(slide_id) or []
        return {
            **slide_data,
            'id': slide_id,
            'speaker_notes': note,
            'approved_takeaways': takeaways
        }

    slides = [
        with_notes({'title': 'Weekly status report', 'subtitle': f'Week ending {period}', 'kind': 'cover', 'paragraphs': ['5FLOW TRANSFORMATION PROGRAM', scope]}, 'cover', f'Cover slide for 5Flow weekly status report, week ending {period}.'),
        with_notes({'title': 'Executive dashboard', 'subtitle': scope, 'kind': 'metrics', 'metrics': [
            metric('Tickets closed', 'closed', 'During the reporting week'),
            metric('Median cycle time', 'cycle', 'Started to completed · 30-day window', 'd'),
            metric('Continuous testing (CT)', 'ct', 'Caught ÷ (caught + escaped)', '%'),
            metric('Client incidents', 'incidents', 'Client-visible Sev 1 & 2 incidents'),
            metric('Flow efficiency', 'flow', 'Active time ÷ elapsed time', '%'),
            metric('Rework effort', 'rework', 'Rework hours ÷ all effort hours', '%'),
            metric('Team utilisation', 'utilisation', 'Worked hours ÷ available hours', '%'),
            metric('Open backlog', 'open', 'At the reporting cutoff')]}, 'exec_summary', f'Executive dashboard highlights: closed {value("closed")} tickets with {value("cycle", "d")} median cycle time.'),
        with_notes(table('Program health', 'Workstream owners and delivery progress', ['Workstream', 'Owner', 'Health', 'Progress'], [[w['name'], w['owner'], w['health'], f"{w['progress']}%"] for w in workspace.get('workstreams', [])]), 'program_health', 'Review of active workstreams and delivery progress milestones.'),
        with_notes({'title': 'Delivery flow', 'subtitle': 'Weekly tickets opened and closed', 'kind': 'flow', 'series': workspace.get('weeklyData', [])}, 'delivery_flow', 'Weekly tickets opened vs closed flow trend.'),
        with_notes(table('Quality and rework', scope, ['Release', 'Sev 1', 'Sev 2', 'Sev 3', 'Sev 4'], tables.get('releases', [])), 'quality_rework', 'Quality incidents and defects classified by severity.'),
        with_notes({'title': 'Regression effectiveness', 'subtitle': scope, 'kind': 'metrics', 'metrics': [metric('Regression cases', 'cases', 'Published regression inventory'), metric('Automated coverage', 'automated', 'Automated cases ÷ all cases', '%'), metric('Detection effectiveness', 'ct', 'Within the source reporting cohort', '%'), metric('Flaky test rate', 'flaky', 'Intermittent failures ÷ runs', '%')]}, 'regression_effectiveness', 'Automated testing and regression effectiveness indicators.'),
        with_notes(table('Engineering effort', 'Hours by activity', ['Activity', 'Hours', 'Share'], tables.get('effort', [])), 'engineering_effort', 'Breakdown of engineering effort hours by activity.'),
        with_notes(table('Customer ticket matrix', f'{scope} · SC and client ticket cohorts',
                         ['Application', 'SC total', 'SC closed', 'SC open', 'Client new', 'Client closed', 'Client open', 'SLA breaches'],
                         [[project['name'], *(cell(project['customerTickets'].get(key)) for key in
                            ('scTotal', 'scClosed', 'scOpen', 'customerRaised', 'customerClosed', 'customerOpen', 'slaBreaches'))]
                          for project in workspace.get('projectReports', []) if 'customerTickets' in project]),
                   'client_impact', 'SC and client ticket counts can cover different cohorts. A dash means data is unavailable.'),
        with_notes(table('Regression matrix', f'{scope} · Continuous Testing (CT) = caught ÷ (caught + escaped)',
                         ['Application', 'Cases', 'Automated', 'Caught', 'Escaped', 'CT', 'Flaky', 'Execution'],
                         [[row['application'], cell(row['cases']), cell(row['automatedCoverage'], '%'), cell(row['caught']),
                           cell(row['escaped']), cell(row['ct'], '%'), cell(row['flaky'], '%'), cell(row['execution'])]
                          for row in workspace.get('regressionMatrix', [])]),
                   'regression_matrix', 'Rates and counts use the recorded quality cohort. A dash means data is unavailable.'),
        with_notes({'title': 'Staffing and capacity', 'subtitle': scope, 'kind': 'metrics', 'metrics': [metric('Team utilisation', 'utilisation', 'Worked hours ÷ available hours', '%'), metric('Contractor share', 'contractor', 'Contractors ÷ onboarded roster', '%'), metric('Attrition', 'attrition', 'Within the source reporting cohort'), metric('Onboarding time', 'onboarding', 'Days to complete onboarding', 'd')]}, 'staffing_capacity', 'Team utilization, contractor ratios, and capacity metrics.'),
        with_notes(table('Risks and decisions', 'Review status', ['Item', 'Owner', 'Status'], [['Cycle-time definition', 'Report owner', 'Reviewed' if 'cycle' in workspace.get('resolved', []) else 'Confirmation needed']]), 'risks_decisions', 'Key program risks, blockers, and sign-off decisions.'),
        with_notes(table('Metric definitions', 'Reporting timezone · ' + workspace.get('timezone', 'UTC'), ['Metric', 'Definition'], [['Throughput', 'Distinct eligible tickets closed this week, excluding cancelled'], ['Cycle time', 'Median Started-to-Completed days for completions in 30 days'], ['Continuous Testing (CT)', 'Regressions caught divided by caught plus escaped'], ['Flow efficiency', 'Summed active seconds ÷ elapsed seconds for eligible completions'], ['Rework', 'Rework hours ÷ eligible effort hours'], ['Comparison', 'Matching seven-day windows; unknown values stay unavailable']]), 'metric_definitions', 'Reference definitions for throughput, cycle time, and flow metrics.'),
        with_notes({'title': 'Next week focus', 'subtitle': 'Executive commentary and priorities', 'kind': 'text', 'paragraphs': [workspace.get('notes') or 'Executive commentary has not been added.', workspace.get('focus') or 'Next week’s priorities have not been added.']}, 'next_week_focus', 'Executive commentary and next sprint commitments.'),
    ]

    projects = []
    story_slides = []
    evidence_slides = []

    def chart(title, subtitle, labels, series):
        if not labels:
            return table(title, subtitle, [], [])
        return {'title': title, 'subtitle': subtitle, 'kind': 'chart',
                'chart': {'labels': labels, 'series': [{'name': key, 'values': values} for key, values in series]}}

    def append_tables(common, key, title, subtitle, headers, rows):
        for offset in range(0, len(rows), 10):
            suffix = f' ({offset // 10 + 1}/{(len(rows) + 9) // 10})' if len(rows) > 10 else ''
            evidence_slides.append(with_notes({
                **common, **table(title + suffix, subtitle, headers, rows[offset:offset + 10])
            }, f'{key}_{offset // 10}'))

    # Ensure DragonFly is first, then MediaBox to match projects order [df, mb]
    ordered_projects = sorted(workspace.get('projectReports', []), key=lambda p: 0 if p.get('id') == 'df' else 1)
    for project in ordered_projects:
        name = project['name']
        pid = project.get('id', name.lower())
        project_metrics = project['metrics']
        status = 'Saved Azure data' if project['dataKind'] == 'live' else 'Sample data' if project['dataKind'] == 'sample' else 'Awaiting project data'
        subtitle = f"{project['project']} / Week ending {period} / {status}"
        def project_metric(label, key, detail, suffix=''):
            number = project_metrics.get(key)
            return {'label': label, 'value': f'{number:g}{suffix}' if number is not None else '—', 'detail': detail if number is not None else 'Awaiting project data'}
        common = {'section': name, 'dataKind': project['dataKind']}
        projects.extend([
            with_notes({**common, 'title': f'{name}: delivery summary', 'subtitle': subtitle, 'kind': 'metrics', 'metrics': [
                project_metric('Work items completed', 'closed', 'During the reporting week'),
                project_metric('Work items opened', 'opened', 'During the reporting week'),
                project_metric('Unresolved backlog', 'open', 'At the reporting cutoff'),
                project_metric('Median cycle time', 'cycle', 'Verifiable starts and completions / 30 days', 'd')]}, f'{pid}_delivery_summary', f'{name} delivery summary for week ending {period}.'),
            with_notes({**common, 'title': f'{name}: delivery trend', 'subtitle': 'Six weeks of project work items opened and completed',
                'kind': 'flow' if project['weeklyData'] else 'text', 'series': project['weeklyData'],
                **({} if project['weeklyData'] else {'paragraphs': ['Project history is not available for this reporting week.']})}, f'{pid}_delivery_trend', f'{name} six-week opened vs completed trajectory.'),
            with_notes({**common, 'title': f'{name}: scope and data quality', 'subtitle': f"{project['organization']} / {project['project']}", 'kind': 'text', 'paragraphs': [
                'Scope covers delivery work items across all project areas, including stories, tasks, bugs and parent items. Test definitions and code-review records are excluded.',
                ' '.join(project['warnings'])], 'savedAt': project['savedAt']}, f'{pid}_scope_quality', f'{name} data quality and reporting cohort scope notes.'),
        ])

        analysis = project.get('analysis')
        pulse = project.get('pulse')
        if not analysis or not pulse:
            continue
        status_rows = analysis['status_distribution']
        estimates = analysis['estimates_by_iteration']
        attention = pulse['attention']
        cutoff = pulse['cutoff']
        top_iterations = estimates[:6]
        story_slides.extend([
            with_notes({**common, 'title': f'{name} weekly delivery brief',
                        'subtitle': f'{status} · Snapshot cutoff {cutoff}',
                        'kind': 'metrics',
                        'metrics': [{'label': label, 'value': str(pulse[key]) if pulse[key] is not None else '—', 'detail': detail}
                                    for label, key, detail in [
                                        ('Opened', 'opened', 'During the reporting window'),
                                        ('Completed', 'completed', 'During the reporting window'),
                                        ('Updated', 'updated', 'During the reporting window'),
                                        ('Customer backlog', 'customer_open', 'Unresolved at cutoff')]]},
                       f'{pid}_weekly_brief',
                       f'{len(attention)} P1/P2 items are unassigned or have been idle for at least 14 days. '
                       f'{analysis["inactive_7d_count"]} unresolved items were idle for at least 7 days and '
                       f'{analysis["inactive_14d_count"]} for at least 14 days.'),
            with_notes({**common, **chart(f'{name} workflow distribution', 'Work items by saved Azure state',
                                           [row['state'] for row in status_rows],
                                           [('Work items', [row['count'] for row in status_rows])])}, f'{pid}_workflow'),
            with_notes({**common, **chart(f'{name} estimate coverage', 'Estimated and unestimated work · up to six largest iterations',
                                           [row['iteration'].rsplit(chr(92), 1)[-1] for row in top_iterations],
                                           [('Estimated', [row['estimated_items'] for row in top_iterations]),
                                            ('Unestimated', [row['total_items'] - row['estimated_items'] for row in top_iterations])])},
                       f'{pid}_estimate_chart'),
        ])
        top_attention = attention[:6]
        if top_attention:
            story_slides.append(with_notes({
                **common,
                **table(f'{name} work that needs action',
                        f'Top {len(top_attention)} of {len(attention):,} unassigned or idle P1/P2 items',
                        ['Azure item', 'Priority', 'Idle days', 'Next action'],
                        [[f"#{row['id']} {row['title'][:85]}", f"P{row['priority']}", row['age_days'], row['action']]
                         for row in top_attention]),
                'row_links': [row['url'] for row in top_attention],
            }, f'{pid}_attention'))
        append_tables(common, f'{pid}_estimates', f'{name} estimates by iteration',
                      'Coverage and recorded story points at cutoff',
                      ['Iteration', 'Items', 'Estimated', 'Coverage', 'Story points'],
                      [[row['iteration'], row['total_items'], row['estimated_items'],
                        f"{row['coverage_pct']}%", row['total_points']] for row in estimates])
        append_tables(common, f'{pid}_workload', f'{name} assignee workload',
                      'Saved workload at the reporting cutoff',
                      ['Assignee', 'Open', 'In progress', 'Story points'],
                      [[row['assignee'], row['open_items'], row['in_progress_items'], row['story_points']]
                       for row in analysis['workload_by_assignee']])
        append_tables(common, f'{pid}_columns', f'{name} saved board columns',
                      'Counts from saved Azure board-column fields',
                      ['Column', 'Work items'],
                      [[row['name'], row['count']] for row in analysis['column_distribution']])

    return slides[:4] + projects + story_slides + slides[4:] + evidence_slides
