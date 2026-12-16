from base64 import b64encode
from io import BytesIO

from PIL import Image, ImageOps
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.admin_scope import department_filter
from app.models import Complaint, ComplaintAssignment, Worker
from app.models.constants import AssignmentEndReason, ComplaintStatus
from app.services.image_service import ImageRejected, validate_image


def thumbnail(data: bytes) -> bytes:
    validate_image(data)
    output = BytesIO()
    try:
        with Image.open(BytesIO(data)) as image:
            image.thumbnail((512, 512))
            oriented = ImageOps.exif_transpose(image).convert("RGB")
            ImageOps.fit(oriented, (256, 256)).save(output, "JPEG", quality=85)
    except (OSError, ValueError) as exc:
        raise ImageRejected("Could not read this photo") from exc
    return output.getvalue()


def photo_url(worker: Worker) -> str | None:
    if not worker.avatar:
        return None
    return "data:image/jpeg;base64," + b64encode(worker.avatar).decode("ascii")


def performance(db: Session, worker_id: int, department_id: int | None) -> dict[str, int]:
    # Only credit the final owner. Earlier transfers are neither pending nor completed.
    completed = (ComplaintAssignment.end_reason == AssignmentEndReason.COMPLETED.value) & (
        Complaint.status == ComplaintStatus.COMPLETED.value
    )
    pending = ComplaintAssignment.is_active.is_(True) & (
        Complaint.status != ComplaintStatus.COMPLETED.value
    )
    count = func.count(Complaint.id.distinct())
    done, remaining, on_time, overdue = db.execute(
        select(
            count.filter(completed),
            count.filter(pending),
            count.filter(completed & (Complaint.resolved_at <= Complaint.sla_deadline)),
            count.filter(pending & (Complaint.sla_deadline < func.now())),
        )
        .select_from(Complaint)
        .join(ComplaintAssignment, ComplaintAssignment.complaint_id == Complaint.id)
        .where(
            ComplaintAssignment.worker_id == worker_id,
            department_filter(Complaint.department_id, department_id),
        )
    ).one()
    return {
        "assigned": done + remaining,
        "completed": done,
        "pending": remaining,
        "on_time": on_time,
        "overdue": overdue,
    }
