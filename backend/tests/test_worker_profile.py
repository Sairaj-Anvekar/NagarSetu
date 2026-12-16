from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException, Response
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.v1.worker_tasks import upload_photo
from app.api.v1.workers import worker_details
from app.models import Worker
from app.services.worker_profile import performance


def test_photo_is_resized_and_invalid_replacement_keeps_thumbnail():
    worker = Worker()
    source = BytesIO()
    Image.new("RGB", (640, 480)).save(source, "PNG")
    source.seek(0)
    db = Mock()
    result = upload_photo(Response(), worker, db, SimpleNamespace(file=source))
    assert result["photo"].startswith("data:image/jpeg;base64,")
    original = worker.avatar
    assert Image.open(BytesIO(original)).size == (256, 256)
    with pytest.raises(HTTPException) as error:
        upload_photo(Response(), worker, db, SimpleNamespace(file=BytesIO(b"bad")))
    assert error.value.status_code == 422
    assert worker.avatar == original
    db.commit.assert_called_once()


def test_other_department_cannot_see_details():
    db = Mock()
    db.get.return_value = Worker(department_id=5)
    with pytest.raises(HTTPException) as error:
        worker_details(1, Response(), db, SimpleNamespace(department_id=4))
    assert error.value.status_code == 404


def test_performance_excludes_transfers_and_respects_department():
    with Session(create_engine("sqlite://")) as db:
        db.connection().connection.driver_connection.executescript("""
            CREATE TABLE complaint (id, department_id, status, sla_deadline, resolved_at);
            CREATE TABLE complaint_assignment (complaint_id, worker_id, is_active, end_reason);
            INSERT INTO complaint VALUES
                (1, 2, 'Completed', '2025-02-02', '2025-02-01'),
                (2, 2, 'Submitted', '2000-01-01', NULL),
                (3, 3, 'Completed', '2025-02-02', '2025-02-03'),
                (4, 2, 'In-Progress', '2999-01-01', NULL);
            INSERT INTO complaint_assignment VALUES
                (1, 7, 0, 'completed'), (2, 7, 1, NULL),
                (3, 7, 0, 'completed'), (4, 7, 0, 'reassigned'), (4, 9, 1, NULL);
        """)
        assert performance(db, 7, None) == {
            "assigned": 3, "completed": 2, "pending": 1, "on_time": 1, "overdue": 1
        }
        assert performance(db, 7, 2)["completed"] == 1
        assert performance(db, 8, None)["assigned"] == 0
