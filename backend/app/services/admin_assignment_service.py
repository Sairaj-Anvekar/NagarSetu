from datetime import UTC, datetime

from sqlalchemy import select

from app.core.admin_scope import admin_department, department_filter
from app.models import Complaint, ComplaintAssignment, Worker
from app.models.constants import ActorType, LogEvent
from app.services import assignment_service, complaint_log_service, notification_service
from app.services.admin_complaint_service import ComplaintNotFound


class AssignmentConflict(Exception):
    pass


def get_complaint(db, department_id, complaint_id, *, lock=False):
    stmt = select(Complaint).where(
        Complaint.id == complaint_id, department_filter(Complaint.department_id, department_id)
    )
    if lock:
        stmt = stmt.with_for_update()
    complaint = db.scalars(stmt).first()
    if complaint is None:
        raise ComplaintNotFound()
    return complaint


def eligible_workers(db, department_id, complaint_id):
    complaint = get_complaint(db, department_id, complaint_id)
    if complaint.status != "Submitted":
        return []
    candidates = sorted(
        assignment_service.get_candidates(db, complaint),
        key=assignment_service.candidate_sort_key,
    )
    workers = {w.id: w for w in db.scalars(
        select(Worker).where(Worker.id.in_([c.worker_id for c in candidates]))
    ).all()}
    return [
        {"id": c.worker_id, "name": workers[c.worker_id].name, "active_tasks": c.workload}
        for c in candidates
    ]


def assign(db, admin, complaint_id, worker_id, expected_worker_id):
    complaint = get_complaint(db, admin_department(admin), complaint_id, lock=True)
    if complaint.status != "Submitted":
        raise AssignmentConflict("Only submitted complaints can be assigned or reassigned.")
    current = assignment_service.get_active_assignment(db, complaint.id)
    # Retrying an already successful assignment is harmless.
    if current and current.worker_id == worker_id:
        return
    if (current.worker_id if current else None) != expected_worker_id:
        raise AssignmentConflict("Assignment has changed. Refresh before trying again.")
    worker = db.scalars(select(Worker).where(Worker.id == worker_id).with_for_update()).first()
    if (
        worker is None or not worker.is_active or complaint.zone_id is None
        or worker.department_id != complaint.department_id or worker.zone_id != complaint.zone_id
    ):
        raise AssignmentConflict("This worker is no longer eligible for this complaint.")
    now = datetime.now(UTC)
    if current:
        current.is_active = False
        current.ended_at = now
        current.end_reason = "reassigned"
        db.flush()
    db.add(ComplaintAssignment(complaint_id=complaint.id, worker_id=worker.id, is_active=True))
    worker.last_assigned_at = now
    complaint_log_service.add_log(
        db, complaint.id, LogEvent.ASSIGNED, ActorType.ADMIN, str(admin.id),
        {"worker_id": worker.id, "previous_worker_id": expected_worker_id},
    )
    db.flush()
    notification_service.queue_status_notice(db, complaint, "Assigned")
