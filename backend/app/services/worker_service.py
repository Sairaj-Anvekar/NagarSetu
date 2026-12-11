import secrets

from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.admin_scope import department_filter
from app.core.security import hash_secret
from app.models import Complaint, ComplaintAssignment, Department, Worker, Zone
from app.schemas.workers import WorkerCreate
from app.services import assignment_service


class DuplicatePhone(Exception):
    pass


def list_workers(
    db: Session, page: int, page_size: int, department_id: int | None
) -> tuple[list[Worker], int]:
    count_stmt = (
        select(func.count())
        .select_from(Worker)
        .where(department_filter(Worker.department_id, department_id))
    )
    total = db.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    stmt = (
        select(Worker)
        .where(department_filter(Worker.department_id, department_id))
        .options(joinedload(Worker.department), joinedload(Worker.zone))
        .order_by(Worker.id)
        .offset(offset)
        .limit(page_size)
    )
    workers = list(db.scalars(stmt).unique().all())
    return workers, total


def create_worker(
    db: Session, data: WorkerCreate, department_id: int | None
) -> Worker:
    target_department = department_id if department_id is not None else data.department_id
    if target_department is None or db.get(Department, target_department) is None:
        raise RequestValidationError([{
            "loc": ("body", "department_id"), "msg": "Choose a valid department",
            "type": "value_error",
        }])
    zone = db.get(Zone, data.zone_id)
    if not zone:
        raise RequestValidationError(
            [
                {
                    "loc": ("body", "zone_id"),
                    "msg": "Zone not found",
                    "type": "value_error",
                }
            ]
        )

    existing_phone = db.scalar(select(Worker).where(Worker.phone == data.phone))
    if existing_phone:
        raise DuplicatePhone()

    generated_pin = f"{secrets.randbelow(10000):04d}"

    worker = Worker(
        name=data.name,
        phone=data.phone,
        pin_hash=hash_secret(generated_pin),
        department_id=target_department,
        zone_id=data.zone_id,
        is_active=True,
    )
    db.add(worker)
    try:
        db.flush()
        if worker.is_active:
            assignment_service.assign_pending(
                db, department_id=worker.department_id, zone_id=worker.zone_id
            )
        db.commit()
        db.refresh(worker)
    except IntegrityError:
        db.rollback()
        raise DuplicatePhone() from None

    worker.generated_pin = generated_pin
    return worker


def set_worker_active(
    db: Session, worker_id: int, is_active: bool, department_id: int | None
) -> Worker | None:
    worker = db.get(
        Worker,
        worker_id,
        options=[joinedload(Worker.department), joinedload(Worker.zone)],
    )
    if not worker or (department_id is not None and worker.department_id != department_id):
        return None

    was_active = worker.is_active
    worker.is_active = is_active
    db.flush()

    if was_active and not is_active:
        assignment_service.release_worker_tasks(db, worker_id)
    elif not was_active and is_active:
        assignment_service.assign_pending(
            db, department_id=worker.department_id, zone_id=worker.zone_id
        )

    db.commit()
    db.refresh(worker)
    return worker


def active_task_counts(db: Session, worker_ids: list[int]) -> dict[int, int]:
    if not worker_ids:
        return {}

    rows = db.execute(
        select(ComplaintAssignment.worker_id, func.count(ComplaintAssignment.id))
        .join(Complaint, ComplaintAssignment.complaint_id == Complaint.id)
        .where(
            ComplaintAssignment.worker_id.in_(worker_ids),
            ComplaintAssignment.is_active.is_(True),
            Complaint.status != "Completed",
        )
        .group_by(ComplaintAssignment.worker_id)
    ).all()

    return {int(row[0]): int(row[1]) for row in rows}


def update_placement(db, worker_id, data, department_id):
    worker = db.scalars(select(Worker).where(Worker.id == worker_id).with_for_update()).first()
    if worker is None or (department_id is not None and worker.department_id != department_id):
        return None
    target_dept = data.department_id or worker.department_id
    target_zone = data.zone_id or worker.zone_id
    for field, model, value in (("department_id", Department, target_dept),
                                ("zone_id", Zone, target_zone)):
        if db.get(model, value) is None or (
            field == "department_id" and department_id is not None and value != department_id
        ):
            raise RequestValidationError([{
                "loc": ("body", field), "msg": "Invalid assignment", "type": "value_error",
            }])
    changed = target_dept != worker.department_id or target_zone != worker.zone_id
    active = worker.is_active if data.is_active is None else data.is_active
    if changed or not active:
        worker.is_active = False
        db.flush()
        assignment_service.release_worker_tasks(db, worker.id)
    worker.department_id = target_dept
    worker.zone_id = target_zone
    worker.is_active = active
    db.flush()
    if active:
        assignment_service.assign_pending(db, department_id=target_dept, zone_id=target_zone)
    db.commit()
    db.refresh(worker)
    return worker


def list_departments(
    db: Session, page: int, page_size: int, department_id: int | None
) -> tuple[list[Department], int]:
    count_stmt = (
        select(func.count())
        .select_from(Department)
        .where(department_filter(Department.id, department_id))
    )
    total = db.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    stmt = (
        select(Department)
        .where(department_filter(Department.id, department_id))
        .order_by(Department.id)
        .offset(offset)
        .limit(page_size)
    )
    departments = list(db.scalars(stmt).all())
    return departments, total


def list_zones(
    db: Session, page: int, page_size: int
) -> tuple[list[Zone], int]:
    total = db.scalar(select(func.count()).select_from(Zone)) or 0
    offset = (page - 1) * page_size
    stmt = (
        select(Zone)
        .order_by(Zone.id)
        .offset(offset)
        .limit(page_size)
    )
    zones = list(db.scalars(stmt).all())
    return zones, total
