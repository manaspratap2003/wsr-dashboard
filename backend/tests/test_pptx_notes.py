"""Verify draft metadata survives an Azure refresh and reaches the exported deck."""
import io
import zipfile
from unittest.mock import patch

from app.schemas import PullBatch
from app.services import project_reports

from test_backend import CountingConnector, PERIOD, configure


def test_pptx_export_with_speaker_notes(signed_in, application):
    workspace = signed_in.get('/api/workspace', params={'period': PERIOD}).json()
    note = 'Verify the new customer workflow before the next release.'
    draft = {'summary': 'Draft from the prior snapshot'}
    result = signed_in.patch(f'/api/periods/{PERIOD}/draft', json={
        'version': workspace['version'],
        'notes': 'Weekly commentary',
        'focus': 'Next steps',
        'speaker_notes': {'cover': note},
        'ai_draft': draft,
    })
    assert result.status_code == 200
    application.state.connectors.register('ado', CountingConnector())
    configure(signed_in)
    pull = signed_in.post('/api/pulls', json={'period': PERIOD})
    assert pull.status_code == 200
    assert pull.json()['run']['status'] == 'succeeded'
    saved = signed_in.get('/api/workspace', params={'period': PERIOD}).json()
    assert saved['speakerNotes'] == {'cover': note}
    assert saved['aiDraft'] == draft
    assert saved['notes'] == 'Weekly commentary'
    assert saved['focus'] == 'Next steps'

    with (
        patch.object(project_reports, 'build_project_reports', wraps=project_reports.build_project_reports) as rebuild,
        patch.object(PullBatch, 'model_validate', wraps=PullBatch.model_validate) as validate,
    ):
        response = signed_in.patch(f'/api/periods/{PERIOD}/draft', json={
            'version': saved['version'], 'notes': saved['notes'], 'focus': saved['focus'],
        })
        assert response.status_code == 200
        rebuild.assert_not_called()
        validate.assert_not_called()

    report = signed_in.post('/api/reports', json={
        'period': PERIOD, 'title': 'WSR Presentation with Notes', 'selection': [0],
    })
    assert report.status_code == 201
    download = signed_in.get(f"/api/reports/{report.json()['id']}/download")
    assert download.status_code == 200
    assert download.headers['content-type'] == 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert note in archive.read('ppt/notesSlides/notesSlide1.xml').decode()

    cleared = signed_in.patch(f'/api/periods/{PERIOD}/draft', json={
        'version': response.json()['version'], 'notes': '', 'focus': '', 'ai_draft': None,
    })
    assert cleared.status_code == 200
    assert signed_in.get('/api/workspace', params={'period': PERIOD}).json()['aiDraft'] is None
