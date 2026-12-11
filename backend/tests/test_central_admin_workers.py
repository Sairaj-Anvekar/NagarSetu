import uuid
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.exceptions import RequestValidationError

from app.core.admin_scope import admin_department, department_filter
from app.core.security import verify_secret
from app.models import Complaint, Department, Worker, Zone
from app.schemas.workers import WorkerCreate, WorkerUpdate
from app.services import task_service, worker_service


def test_central_scope_requires_explicit_flag():
    assert admin_department(SimpleNamespace(department_id=2)) == 2
    assert admin_department(SimpleNamespace(department_id=2, is_central=False)) == 2
    assert admin_department(SimpleNamespace(department_id=2, is_central=True)) is None
    assert str(department_filter(Complaint.department_id, None)) == "true"
    assert "complaint.department_id =" in str(department_filter(Complaint.department_id, 2))


def test_creation_generates_pin_and_stores_only_hash(monkeypatch):
    db = Mock()
    db.get.return_value = SimpleNamespace(id=2)
    db.scalar.return_value = None
    monkeypatch.setattr(worker_service.secrets, "randbelow", Mock(return_value=42))
    monkeypatch.setattr(worker_service.assignment_service, "assign_pending", Mock())

    generated = worker_service.create_worker(
        db,
        WorkerCreate(name="Amit P", phone="9000010102", department_id=3, zone_id=2),
        department_id=None,
    )
    assert generated.generated_pin == "0042"
    assert generated.pin_hash != "0042"
    assert verify_secret("0042", generated.pin_hash)
    assert "generated_pin" not in Worker.__table__.columns
    assert db.commit.call_count == 1


def test_scoped_admin_cannot_create_worker_in_another_department(monkeypatch):
    db = Mock()
    db.get.return_value = SimpleNamespace(id=2)
    db.scalar.return_value = None
    monkeypatch.setattr(worker_service.assignment_service, "assign_pending", Mock())
    worker = worker_service.create_worker(
        db, WorkerCreate(name="Rahul G", phone="9000010101", department_id=3, zone_id=2), 1
    )
    assert worker.department_id == 1


def test_transfer_releases_old_tasks_before_assigning_new_department(monkeypatch):
    db = Mock()
    worker = SimpleNamespace(id=7, department_id=1, zone_id=1, is_active=True)
    db.scalars.return_value.first.return_value = worker
    db.get.return_value = object()
    events = []

    def release(session, worker_id):
        events.append(("release", worker.department_id, worker.zone_id, worker.is_active))

    def assign(session, department_id, zone_id):
        events.append(("assign", department_id, zone_id, worker.is_active))

    monkeypatch.setattr(worker_service.assignment_service, "release_worker_tasks", release)
    monkeypatch.setattr(worker_service.assignment_service, "assign_pending", assign)
    result = worker_service.update_placement(
        db, 7, WorkerUpdate(department_id=3, zone_id=2), None
    )
    assert result is worker
    assert events == [("release", 1, 1, False), ("assign", 3, 2, True)]
    db.commit.assert_called_once()


def test_scoped_admin_cannot_transfer_outside_department():
    db = Mock()
    db.scalars.return_value.first.return_value = SimpleNamespace(
        id=7, department_id=1, zone_id=1, is_active=True
    )
    with pytest.raises(RequestValidationError):
        worker_service.update_placement(db, 7, WorkerUpdate(department_id=3), 1)
    db.commit.assert_not_called()


def test_unknown_department_rejected_before_worker_is_created():
    db = Mock()
    db.get.side_effect = lambda model, key: None if model is Department else Zone(id=1)
    with pytest.raises(RequestValidationError):
        worker_service.create_worker(
            db, WorkerCreate(name="Rahul G", phone="9000010101", department_id=99, zone_id=1),
            None,
        )
    db.add.assert_not_called()


def test_direct_task_lookup_enforces_assignment_and_current_department():
    db = Mock()
    db.scalars.return_value.first.return_value = None
    worker = SimpleNamespace(id=7, department_id=3)
    with pytest.raises(task_service.TaskNotFound):
        task_service.get_task(db, worker, uuid.UUID("00000000-0000-0000-0000-000000000001"))
    sql = str(db.scalars.call_args.args[0].compile(compile_kwargs={"literal_binds": True}))
    assert "complaint.department_id = 3" in sql
    assert "complaint_assignment.worker_id = 7" in sql


def test_defer_task_requires_started_in_progress_status(monkeypatch):
    db = Mock()
    worker = SimpleNamespace(id=7, department_id=3)
    complaint = SimpleNamespace(id=uuid.uuid4(), status="Submitted", carry_forward_count=0)
    assignment = SimpleNamespace(is_active=True)
    monkeypatch.setattr(task_service, "_find_active", lambda s, w, cid: (complaint, assignment))
    db.scalars.return_value.first.return_value = None

    with pytest.raises(task_service.TaskConflict, match="must be started"):
        task_service.defer_task(db, worker, complaint.id, "Need equipment")
    assert complaint.carry_forward_count == 0
    assert assignment.is_active is True
