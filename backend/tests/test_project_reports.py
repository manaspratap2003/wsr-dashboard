import io
import zipfile
from datetime import datetime, timezone
from app.models import SourceSnapshot, SourceConnection, ReportPeriod
from app.schemas import PullBatch, Ticket
from app.services.metrics import aggregate
from test_backend import PERIOD


def seed_projects(application):
    def date(day): return datetime(2026, 11, day, tzinfo=timezone.utc)
    batch = PullBatch(complete=True, capabilities=['tickets'], covered_workstreams=['df', 'mb'], stale_workstreams=['mb'], tickets=[
        Ticket(external_id='df:1', workstream_id='df', state='completed', created_at=date(1), started_at=date(2), closed_at=date(4)),
        Ticket(external_id='mb:1', workstream_id='mb', state='completed', created_at=datetime(2026, 10, 29, tzinfo=timezone.utc), started_at=datetime(2026, 10, 30, tzinfo=timezone.utc), closed_at=date(5)),
        Ticket(external_id='mb:2', workstream_id='mb', state='open', created_at=date(2)),
    ])
    with application.state.db() as db:
        source=db.get(SourceConnection, 'ado')
        db.add(SourceSnapshot(source_id='ado', period=PERIOD, source_version=source.version, run_id='test-run', pulled_at='2026-11-07T00:00:00Z', payload=batch.model_dump(mode='json')))
        db.get(ReportPeriod, PERIOD).dataset=aggregate([('ado',batch)],PERIOD,application.state.settings.report_timezone)
        db.commit()


def test_project_sections_have_independent_metrics_charts_and_warnings(signed_in, application):
    seed_projects(application)
    data=signed_in.get('/api/workspace',params={'period':PERIOD}).json()
    assert len(data['slides']) > 18
    estimates = [slide for slide in data['slides'] if slide['id'].endswith('_estimate_chart')]
    assert len(estimates) == 2 and all(slide['chart']['series'][1]['name'] == 'Unestimated' for slide in estimates)
    assert data['slides'][1]['title']=='Executive dashboard'
    df,mb=data['projectReports']
    assert df['metrics']['cycle']==2 and mb['metrics']['cycle']==6
    assert df['metrics']['open']==0 and mb['metrics']['open']==1
    assert not any('stale' in warning for warning in df['warnings'])
    assert any('stale' in warning for warning in mb['warnings'])
    assert all(slide['section']=='Dragonfly' for slide in data['slides'][4:7])
    assert all(slide['section']=='Mediabox' for slide in data['slides'][7:10])
    assert data['slides'][5]['series'] != data['slides'][8]['series']
    response=signed_in.post('/api/reports',json={'period':PERIOD,'title':'Project breakdown','selection':list(range(len(data['slides']))), 'slide_ids':[slide['id'] for slide in data['slides']]})
    assert response.status_code==201
    downloaded=signed_in.get('/api/reports/'+response.json()['id']+'/download')
    with zipfile.ZipFile(io.BytesIO(downloaded.content)) as archive:
        assert len([name for name in archive.namelist() if name.startswith('ppt/charts/chart') and name.endswith('.xml')])==7
        assert '>2d<' in archive.read('ppt/slides/slide5.xml').decode()
        assert '>6d<' in archive.read('ppt/slides/slide8.xml').decode()


def test_unavailable_project_history_is_not_fabricated_and_export_bounds_are_checked(signed_in):
    data=signed_in.get('/api/workspace',params={'period':PERIOD}).json()
    assert data['slides'][5]['kind']=='text' and data['slides'][8]['kind']=='text'
    assert all(project['metrics']['cycle'] is None for project in data['projectReports'])
    response=signed_in.post('/api/reports',json={'period':PERIOD,'title':'Invalid selection','selection':[len(data['slides'])]})
    assert response.status_code==400


def test_reporting_matrices_share_saved_quality_with_powerpoint(signed_in, application):
    from app.schemas import QualityData
    from test_backend import CountingConnector, configure

    class MatrixConnector(CountingConnector):
        async def pull(self, context):
            batch = await super().pull(context)
            original = batch.tickets[0]
            datestamp = datetime(2026, 11, 2, tzinfo=timezone.utc)
            tickets = [
                original.model_copy(update={'client': 'Reporting Client', 'client_visible': True}),
                Ticket(external_id='df:unresolved', workstream_id='df', state='unknown', created_at=datestamp,
                       client='Reporting Client', sla_breached=True),
            ]
            return batch.model_copy(update={
                'tickets': tickets,
                'quality_by_workstream': {
                    'df': QualityData(caught=8, escaped=2, cases=20, automated_cases=12, flaky_runs=1, total_runs=10),
                    'mb': QualityData(caught=18, escaped=2, cases=30, automated_cases=18, flaky_runs=0, total_runs=30),
                },
            })

    application.state.connectors.register('ado', MatrixConnector())
    configure(signed_in)
    pull = signed_in.post('/api/pulls', json={'period': PERIOD})
    assert pull.status_code == 200
    workspace = pull.json()['workspace']
    overall, dragonfly, mediabox = workspace['regressionMatrix']
    assert [row['ct'] for row in (overall, dragonfly, mediabox)] == [86.7, 80, 90]
    assert overall['automatedCases'] == 30
    df, mb = workspace['projectReports']
    assert df['customerTickets']['scTotal'] is None
    assert df['customerTickets']['customerOpen'] == 1
    assert df['customerTickets']['slaBreaches'] == 1
    assert mb['customerTickets']['customerClosed'] == 1
    assert df['deliveryScorecard']['backlog'] == df['analysis']['open_count'] == 1

    index = next(index for index, slide in enumerate(workspace['slides']) if slide['id'] == 'regression_matrix')
    saved = signed_in.post('/api/reports', json={'period': PERIOD, 'title': 'Regression matrix', 'selection': [index],
                                               'slide_ids': ['regression_matrix']})
    assert saved.status_code == 201
    download = signed_in.get(f"/api/reports/{saved.json()['id']}/download")
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        text = archive.read('ppt/slides/slide1.xml').decode()
        assert 'Regression matrix' in text
        assert 'Dragonfly' in text
        assert '86.7%' in text
