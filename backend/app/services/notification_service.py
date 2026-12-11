from __future__ import annotations

import logging
import sys
from uuid import UUID

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Complaint
from app.services import bot_messages
from app.services.telegram_api import TelegramClient, TelegramError

logger = logging.getLogger(__name__)


def queue_status_notice(db: Session, complaint: Complaint, status: str) -> None:
    """Capture primitive notice data before commit, never send for rolled-back work."""
    if not get_settings().telegram_bot_token:
        return
    try:
        citizen = complaint.citizen
        if citizen is None or citizen.telegram_chat_id is None:
            return
        transaction = db.get_nested_transaction() or db.get_transaction()
        notice = (citizen.telegram_chat_id, complaint.tracking_code, status)
        pending = db.info.setdefault("telegram_status_notices", [])
        if not any(item[1] == notice for item in pending):
            pending.append((transaction, notice))
    except Exception as exc:
        logger.warning("Could not prepare status notice (%s)", type(exc).__name__)


def send_status_notice(chat_id: int, tracking_code: str, status: str) -> bool:
    client = _make_client()
    if client is None:
        return False
    messages = {
        "Assigned": "Your complaint has been assigned to a field worker.",
        "In-Progress": "Work has started on your complaint.",
    }
    reply_markup = (
        None if status == "In-Progress" else bot_messages.receipt_keyboard(tracking_code)
    )
    try:
        client.send_message(
            chat_id,
            f"{messages[status]}\n\nTracking ID: {tracking_code}",
            reply_markup=reply_markup,
        )
        return True
    except Exception as exc:
        logger.warning("Status notice failed (%s)", type(exc).__name__)
        return False
    finally:
        client.close()


@event.listens_for(Session, "after_commit")
def _send_committed_status_notices(db: Session) -> None:
    if db.in_nested_transaction():
        return
    for _, notice in db.info.pop("telegram_status_notices", []):
        try:
            send_status_notice(*notice)
        except Exception as exc:
            # Notification delivery must never turn a committed operation into an error.
            logger.warning("Status notice failed (%s)", type(exc).__name__)


@event.listens_for(Session, "after_soft_rollback")
def _discard_rolled_back_status_notices(db: Session, previous_transaction) -> None:
    pending = db.info.pop("telegram_status_notices", [])
    for transaction, notice in pending:
        ancestor = transaction
        while ancestor is not None and ancestor is not previous_transaction:
            ancestor = ancestor.parent
        if ancestor is None and previous_transaction.parent is not None:
            db.info.setdefault("telegram_status_notices", []).append((transaction, notice))


@event.listens_for(Session, "after_transaction_end")
def _clear_finished_status_notices(db: Session, transaction) -> None:
    # Session.close() can end a transaction without after_soft_rollback.
    if transaction.parent is None:
        db.info.pop("telegram_status_notices", None)


def _make_client() -> TelegramClient | None:
    settings = get_settings()
    if not settings.telegram_bot_token:
        return None
    return TelegramClient(
        token=settings.telegram_bot_token,
        base_url=settings.telegram_api_base,
    )


def prepare_completion_notice(
    db: Session,
    complaint_id: UUID | str,
) -> dict[str, int | str] | None:
    stmt = (
        select(Complaint)
        .join(Complaint.citizen)
        .where(Complaint.id == complaint_id)
    )
    complaint = db.execute(stmt).scalar_one_or_none()
    if complaint is None or complaint.citizen is None:
        return None
    chat_id = complaint.citizen.telegram_chat_id
    if chat_id is None:
        return None
    return {
        "chat_id": chat_id,
        "tracking_code": complaint.tracking_code,
        "category": complaint.category,
    }


def send_completion_notice(
    chat_id: int,
    tracking_code: str,
    category: str,
    note: str,
    photo_bytes: bytes,
) -> bool:
    mod = sys.modules[__name__]
    client: TelegramClient | None = mod._make_client()
    if client is None:
        logger.info("Telegram not configured, completion notice skipped")
        return False

    text = bot_messages.format_completion(tracking_code, category, note)
    try:
        try:
            client.send_photo(chat_id, photo_bytes, caption=text)
            return True
        except TelegramError:
            client.send_message(chat_id, text)
            return True
    except TelegramError:
        return False
    except Exception as exc:
        logger.warning(
            "Failed to send completion notice (%s)",
            type(exc).__name__,
        )
        return False

