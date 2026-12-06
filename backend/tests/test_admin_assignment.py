from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.services import admin_assignment_service as service


@pytest.fixture
def context(monkeypatch):
    db = Mock()
    admin = SimpleNamespace(id=1, department_id=2)
    complaint = SimpleNamespace(id=uuid4(), status="Submitted", department_id=2, zone_id=3)
    worker = SimpleNamespace(id=4, is_active=True, department_id=2, zone_id=3)
    monkeypatch.setattr(service, "get_complaint", Mock(return_value=complaint))
    monkeypatch.setattr(
        service.assignment_service, "get_active_assignment", Mock(return_value=None)
    )
    monkeypatch.setattr(service.complaint_log_service, "add_log", Mock())
    monkeypatch.setattr(service.notification_service, "queue_status_notice", Mock())
    db.scalars.return_value.first.return_value = worker
    return db, admin, complaint, worker


def test_assignment_and_idempotent_retry(context):
    db, admin, complaint, worker = context
    service.assign(db, admin, complaint.id, worker.id, None)
    assert db.add.call_count == 1
    assignment = db.add.call_args.args[0]
    assert assignment.worker_id == worker.id
    service.assignment_service.get_active_assignment.return_value = assignment
    service.assign(db, admin, complaint.id, worker.id, None)
    assert db.add.call_count == 1
    assert service.complaint_log_service.add_log.call_count == 1


@pytest.mark.parametrize(
    'field,value', [('is_active', False), ('department_id', 9), ('zone_id', 9)]
)
def test_rejects_ineligible_worker(context, field, value):
    db, admin, complaint, worker = context
    setattr(worker, field, value)
    with pytest.raises(service.AssignmentConflict):
        service.assign(db, admin, complaint.id, worker.id, None)
    db.add.assert_not_called()


@pytest.mark.parametrize('status', ['In-Progress', 'Completed'])
def test_rejects_non_submitted_complaint(context, status):
    db, admin, complaint, worker = context
    complaint.status = status
    with pytest.raises(service.AssignmentConflict):
        service.assign(db, admin, complaint.id, worker.id, None)
    db.add.assert_not_called()


def test_reassignment_detects_stale_selection(context):
    db, admin, complaint, worker = context
    previous = SimpleNamespace(worker_id=8, is_active=True)
    service.assignment_service.get_active_assignment.return_value = previous
    with pytest.raises(service.AssignmentConflict):
        service.assign(db, admin, complaint.id, worker.id, None)
    assert previous.is_active
    service.assign(db, admin, complaint.id, worker.id, 8)
    assert not previous.is_active
    assert previous.end_reason == 'reassigned'
    assert db.add.call_count == 1
