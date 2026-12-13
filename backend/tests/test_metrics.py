from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.schemas import CapacityData, EffortEntry, PullBatch, QualityData, Ticket
from app.services.metrics import aggregate, window


def test_cutoffs_cancellations_missing_values_and_canonical_links():
    start, end = window('2026-11-06', 'Asia/Kolkata')
    def ticket(identity, closed=None, state='completed'):
        return Ticket(external_id=identity, workstream_id='w2', state=state, created_at=start - timedelta(days=20), started_at=start - timedelta(days=2), closed_at=closed)
    batch = PullBatch(complete=True, capabilities=['tickets', 'incidents'], tickets=[ticket('at-start', start), ticket('at-end', end), ticket('cancelled', start + timedelta(days=1), 'cancelled'), ticket('backlog', state='open')])
    result = aggregate([('jira', batch)], '2026-11-06', 'Asia/Kolkata')
    assert result['metrics']['closed'] == 1
    assert result['metrics']['open'] == 2
    assert result['metrics']['incidents'] == 0
    assert result['metrics']['regression'] is None
    assert result['metrics']['cycle'] == 2
    mirrored = ticket('mirror', start).model_copy(update={'canonical_id': 'confirmed-shared-ticket'})
    original = ticket('original', start).model_copy(update={'canonical_id': 'confirmed-shared-ticket'})
    deduplicated = aggregate([('ado', PullBatch(complete=True, capabilities=['tickets'], tickets=[original])), ('jira', PullBatch(complete=True, capabilities=['tickets'], tickets=[mirrored]))], '2026-11-06', 'Asia/Kolkata')
    assert deduplicated['metrics']['closed'] == 1


def test_effort_capacity_quality_and_active_time():
    start, _ = window('2026-11-06', 'Asia/Kolkata')
    batch = PullBatch(complete=True, capabilities=['tickets', 'effort', 'capacity', 'quality'],
        tickets=[Ticket(external_id='1', workstream_id='w2', state='completed', created_at=start - timedelta(days=2), started_at=start, closed_at=start + timedelta(days=2), active_seconds=86400)],
        effort=[EffortEntry(external_id='a', workstream_id='w2', date=start.date(), activity='Development', hours=75), EffortEntry(external_id='b', workstream_id='w2', date=start.date(), activity='Rework', hours=25)],
        capacity=CapacityData(available_hours=100, worked_hours=80),
        quality=QualityData(caught=9, escaped=1, cases=100, automated_cases=60, flaky_runs=2, total_runs=100))
    metrics = aggregate([('jira', batch)], '2026-11-06', 'Asia/Kolkata')['metrics']
    assert metrics['rework'] == 25
    assert metrics['utilisation'] == 80
    assert metrics['regression'] == 90
    assert metrics['automated'] == 60
    assert metrics['flow'] == 50
    assert metrics['flaky'] == 2


def test_invalid_lifecycle_and_duplicate_records_are_rejected():
    start, _ = window('2026-11-06', 'Asia/Kolkata')
    with pytest.raises(ValidationError):
        Ticket(external_id='1', workstream_id='w2', state='completed', created_at=start)
    record = Ticket(external_id='1', workstream_id='w2', state='open', created_at=start)
    with pytest.raises(ValidationError):
        PullBatch(complete=True, capabilities=['tickets'], tickets=[record, record])
    with pytest.raises(ValidationError):
        QualityData(caught=1, escaped=0, cases=1, automated_cases=2, flaky_runs=0, total_runs=0)
