import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select

from ..models import ReportPeriod, SavedReport, SourceConnection, Workstream
from .report_document import build_slides
from .report_matrices import regression_row


def empty_metrics():
    return {key: None for key in ['closed', 'delta', 'cycle', 'cycleDelta', 'ct', 'regression', 'regressionDelta', 'incidents', 'incidentDelta', 'open', 'opened', 'flow', 'rework', 'utilisation', 'cases', 'automated', 'flaky', 'contractor', 'attrition', 'onboarding']}


def current_period(timezone):
    today = datetime.now(ZoneInfo(timezone)).date()
    return (today - timedelta(days=(today.weekday() - 4) % 7)).isoformat()


def get_period(db, period, *, create=False):
    record = db.get(ReportPeriod, period)
    if not record and create:
        record = ReportPeriod(period=period, dataset={'kind': 'empty', 'metrics': empty_metrics(), 'weeklyData': [], 'workstreamMetrics': {}, 'tables': {}})
        db.add(record)
        db.flush()
    if not record:
        raise HTTPException(404, 'Reporting period not found.')
    return record


def source_payload(source, registry):
    scope = ', '.join(value['project'] for value in json.loads(source.scope).values()) if source.auth_type == 'personal_pat' else source.scope
    return {'id': source.id, 'name': source.name, 'description': source.description, 'initials': source.initials, 'color': source.color, 'url': source.url, 'scope': scope, 'connected': source.enabled, 'authType': 'pat' if source.auth_type == 'personal_pat' else source.auth_type, 'username': source.username, 'hasCredentials': bool(source.credential_cipher), 'adapterReady': registry.ready(source.id), 'version': source.version, 'lastPullAt': source.last_pull_at, 'lastError': source.last_error}


def report_payload(report):
    return {'id': report.id, 'title': report.title, 'date': report.period, 'createdAt': report.created_at, 'status': report.status, 'dataKind': report.snapshot.get('dataKind', 'empty')}


def presentation_payload(db, record, settings):
    from .project_reports import project_reports

    dataset = record.dataset
    streams = []
    for stream in db.scalars(select(Workstream).order_by(Workstream.position, Workstream.id)):
        counts = dataset.get('workstreamMetrics', {}).get(stream.id, {})
        streams.append({'id': stream.id, 'name': stream.name, 'short': stream.short, 'color': stream.color, 'description': stream.description, 'owner': stream.owner, 'source': stream.source, 'open': counts.get('open'), 'closed': counts.get('closed'), 'health': stream.health, 'progress': stream.progress, 'version': stream.version})
    result = {
        'period': record.period, 'version': record.version, 'timezone': settings.report_timezone,
        'notes': record.notes, 'focus': record.focus, 'resolved': record.resolved,
        'speakerNotes': dataset.get('speakerNotes', {}), 'aiDraft': dataset.get('aiDraft'),
        'approvedTakeaways': dataset.get('approvedTakeaways', {}),
        'workstreams': streams, 'dataKind': dataset.get('kind', 'empty'),
        'metrics': {**empty_metrics(), **dataset.get('metrics', {})},
        'weeklyData': dataset.get('weeklyData', []), 'tables': dataset.get('tables', {}),
        'projectReports': project_reports(db, record.period, settings.report_timezone, dataset, settings),
    }
    if 'ct' not in dataset.get('metrics', {}):
        result['metrics']['ct'] = result['metrics']['regression']
    result['regressionMatrix'] = [
        regression_row('All applications', result['dataKind'], result['metrics'], dataset.get('qualityTotals', {})),
        *(project['regression'] for project in result['projectReports']),
    ]
    result['slides'] = build_slides(result)
    return result


def workspace_payload(db, period, settings, registry, user_id=None):
    from .azure_accounts import personal_source

    record = get_period(db, period)
    result = presentation_payload(db, record, settings)
    periods = []
    for item in db.scalars(select(ReportPeriod.period).order_by(ReportPeriod.period.desc())):
        ending = datetime.fromisoformat(item).date()
        beginning = ending - timedelta(days=6)
        periods.append({'value': item, 'label': f'{beginning:%b %-d} – {ending:%b %-d, %Y}', 'ending': ending.strftime('%-d %B %Y')})
    sources = db.scalars(select(SourceConnection).order_by(SourceConnection.id))
    reports = db.scalars(select(SavedReport).order_by(SavedReport.created_at.desc()).limit(50))
    result.update(
        periods=periods,
        sources=[source_payload(personal_source(db, source, user_id, settings), registry) for source in sources],
        reports=[report_payload(report) for report in reports],
        freshness=record.dataset.get('freshness', []),
    )
    return result


def bootstrap(db, settings, password_hash):
    from ..models import User
    fixtures = json.loads((Path(__file__).resolve().parents[1] / 'fixtures.json').read_text())
    initial = fixtures['initialState']
    if settings.bootstrap_email and settings.bootstrap_password:
        existing = db.scalar(select(User).where(User.email == settings.bootstrap_email.lower()))
        if not existing:
            if len(settings.bootstrap_password) < 12:
                raise RuntimeError('BOOTSTRAP_PASSWORD must contain at least 12 characters')
            db.add(User(email=settings.bootstrap_email.lower(), name=settings.bootstrap_name, password_hash=password_hash(settings.bootstrap_password)))
    seed_password = settings.seed_user_password.get_secret_value()
    if settings.app_env == 'development' and settings.seed_users and seed_password:
        if len(seed_password) < 8:
            raise RuntimeError('SEED_USER_PASSWORD must contain at least 8 characters')
        for entry in settings.seed_users.split(','):
            raw_email, _, raw_name = entry.strip().partition(':')
            email = raw_email.strip().lower()
            if email and not db.scalar(select(User).where(User.email == email)):
                display_name = (raw_name.strip() or email.split('@')[0])[:100]
                db.add(User(email=email, name=display_name, password_hash=password_hash(seed_password)))
    for source in initial['sources']:
        if not db.get(SourceConnection, source['id']):
            db.add(SourceConnection(id=source['id'], name=source['name'], description=source['description'], initials=source['initials'], color=source['color']))
    initialized = bool(db.scalar(select(func.count()).select_from(ReportPeriod)))
    for position, stream in enumerate(initial['workstreams']):
        if not initialized and not db.get(Workstream, stream['id']):
            db.add(Workstream(**{key: value for key, value in stream.items() if key not in {'open', 'closed'}}, position=position))
    if settings.seed_demo_data:
        for period, metrics in fixtures['metrics'].items():
            if db.get(ReportPeriod, period):
                continue
            counts = {stream['id']: {'open': stream['open'], 'closed': stream['closed']} for stream in initial['workstreams']}
            if period == '2026-10-30':
                counts = {'mb': {'open': 26, 'closed': 33}, 'df': {'open': 18, 'closed': 25}}
            dataset = {'kind': 'sample', 'metrics': {**metrics, 'flow': 42, 'rework': 10.9, 'utilisation': 84, 'cases': 1240, 'automated': 68, 'flaky': 4.2, 'contractor': 29, 'attrition': 0, 'onboarding': 11}, 'weeklyData': fixtures['weeklyData'] if period == '2026-11-06' else fixtures['weeklyData'][:-1], 'workstreamMetrics': counts, 'tables': {'releases': [['3.6.1', '0', '1', '4', '3'], ['3.6.2', '1', '2', '3', '2'], ['3.6.3 · provisional', '0', '1', '2', '1']], 'effort': [['Development', '412', '35.2%'], ['Testing & automation', '188', '16%'], ['Support', '174', '14.8%'], ['Code review', '96', '8.2%'], ['Rework', '128', '10.9%'], ['Meetings & governance', '110', '9.4%'], ['Planning & grooming', '64', '5.5%']], 'clients': [['Kaufland', '12', '5', '0'], ['Hipp', '9', '3', '1'], ['Westfalenland', '6', '3', '1']]}}
            db.add(ReportPeriod(period=period, notes=initial['notes'] if period == '2026-11-06' else '', focus=initial['focus'] if period == '2026-11-06' else '', dataset=dataset))
    get_period(db, current_period(settings.report_timezone), create=True)
    apply_source_environment(db, settings)
    db.commit()


def apply_source_environment(db, settings):
    """Apply root environment configuration without contacting any provider."""
    # Azure uses user-owned credentials only; remove obsolete shared credentials.
    azure = db.get(SourceConnection, 'ado')
    if azure:
        azure.enabled = False
        azure.credential_cipher = None
        azure.last_error = None
