from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services import assignment_service, notification_service, task_service


@pytest.fixture
def notices(monkeypatch):
    sent = []
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "test-not-live")
    monkeypatch.setattr(notification_service, "send_status_notice", lambda *args: sent.append(args))
    return sent


@pytest.fixture
def complaint():
    return SimpleNamespace(id="complaint-1", tracking_code="GRV-2026-AB12", status="Submitted",
                           citizen=SimpleNamespace(telegram_chat_id=123), zone_id=1)


def test_status_notices_only_after_commit_and_deduplicated(notices, complaint):
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        notification_service.queue_status_notice(db, complaint, "Assigned")
        notification_service.queue_status_notice(db, complaint, "Assigned")
        assert notices == []
        db.commit()
        assert notices == [(123, "GRV-2026-AB12", "Assigned")]
        db.commit()
        assert len(notices) == 1


def test_rollback_does_not_notify_on_later_commit(notices, complaint):
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        notification_service.queue_status_notice(db, complaint, "In-Progress")
        db.rollback()
        db.commit()
        assert notices == []


def test_session_close_discards_pending_notices(notices, complaint):
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        notification_service.queue_status_notice(db, complaint, "Assigned")
        db.close()
        db.commit()
        assert notices == []


def test_savepoint_commit_waits_for_outer_commit(notices, complaint):
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        with db.begin_nested():
            notification_service.queue_status_notice(db, complaint, "Assigned")
        assert notices == []
        db.commit()
        assert notices == [(123, "GRV-2026-AB12", "Assigned")]


def test_savepoint_rollback_discards_only_its_notices(notices, complaint):
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        notification_service.queue_status_notice(db, complaint, "Assigned")
        nested = db.begin_nested()
        notification_service.queue_status_notice(db, complaint, "In-Progress")
        nested.rollback()
        db.commit()
        assert notices == [(123, "GRV-2026-AB12", "Assigned")]


def test_delivery_failure_does_not_fail_commit(notices, complaint, monkeypatch):
    def fail(*args):
        raise RuntimeError("Telegram unavailable")

    monkeypatch.setattr(notification_service, "send_status_notice", fail)
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        notification_service.queue_status_notice(db, complaint, "Assigned")
        db.commit()
        assert "telegram_status_notices" not in db.info


def test_actual_assignment_and_start_queue_notices(notices, complaint, monkeypatch):
    worker = SimpleNamespace(id=7, last_assigned_at=None)
    monkeypatch.setattr(assignment_service, "get_active_assignment", lambda *a: None)
    monkeypatch.setattr(assignment_service, "get_candidates", lambda *a, **k: [
        assignment_service.Candidate(7, 0, None, None),
    ])
    monkeypatch.setattr(assignment_service.complaint_log_service, "add_log", lambda **k: None)
    monkeypatch.setattr(task_service, "_find_active", lambda *a: (complaint, None))
    monkeypatch.setattr(task_service, "to_task", lambda c, now: c)
    with Session(create_engine("sqlite://")) as db:
        db.begin()
        results = iter([complaint, worker])
        monkeypatch.setattr(db, "scalars", lambda *a: SimpleNamespace(first=lambda: next(results)))
        monkeypatch.setattr(db, "add", lambda *a: None)
        monkeypatch.setattr(db, "flush", lambda *a: None)
        assignment_service.assign_complaint(db, complaint.id)
        assert notices == []
        db.commit()
        db.begin()
        task_service.start_task(db, worker, complaint.id)
        assert len(notices) == 1
        db.commit()
        assert notices == [(123, "GRV-2026-AB12", "Assigned"),
                           (123, "GRV-2026-AB12", "In-Progress")]
        with pytest.raises(task_service.TaskConflict):
            task_service.start_task(db, worker, complaint.id)
        db.rollback()
        assert len(notices) == 2


@pytest.mark.parametrize("status, expected, expect_buttons", [
    ("Assigned", "assigned to a field worker", True),
    ("In-Progress", "Work has started", False),
])
def test_status_delivery_message_and_client_cleanup(monkeypatch, status, expected, expect_buttons):
    sent = []
    closed = []
    client = SimpleNamespace(
        send_message=lambda *args, **kwargs: sent.append((args, kwargs)),
        close=lambda: closed.append(True),
    )
    monkeypatch.setattr(notification_service, "_make_client", lambda: client)
    assert notification_service.send_status_notice(123, "GRV-2026-AB12", status)
    assert expected in sent[0][0][1]
    assert "GRV-2026-AB12" in sent[0][0][1]
    if expect_buttons:
        assert sent[0][1]["reply_markup"] is not None
    else:
        assert sent[0][1]["reply_markup"] is None
    assert closed == [True]
