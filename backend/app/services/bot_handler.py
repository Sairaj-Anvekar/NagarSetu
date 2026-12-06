from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.categories import CATEGORIES
from app.core.config import get_settings
from app.models import Zone
from app.services import (
    assignment_service,
    bot_messages,
    citizen_service,
    classification_service,
    complaint_service,
    geocode_service,
    image_service,
    nsfw_check_service,
    session_service,
    storage_service,
    triage_service,
)
from app.services.telegram_api import (
    Incoming,
    TelegramClient,
    TelegramError,
    main_menu_keyboard,
)

logger = logging.getLogger(__name__)

TRACKING_CODE = re.compile(r"^GRV-\d{4}-[A-Za-z0-9]{4}$", re.I)
_VALID_STATES = frozenset(state.value for state in session_service.State)


def _best_effort(fn: Any, *args: Any) -> None:
    try:
        fn(*args)
    except TelegramError as exc:
        logger.warning("Telegram request failed (%s)", type(exc).__name__)


def _typing(client: TelegramClient, chat_id: int) -> None:
    _best_effort(client.send_chat_action, chat_id, "typing")


def _strip_buttons(client: TelegramClient, inc: Incoming) -> None:
    if inc.message_id is not None:
        _best_effort(
            client.edit_message_reply_markup,
            inc.chat_id,
            inc.message_id,
            None,
        )


def _say(
    client: TelegramClient,
    chat_id: int,
    text: str,
    markup: dict | None = None,
    *,
    bind_prompt: bool = True,
) -> bool:
    try:
        sent = client.send_message(
            chat_id, text, reply_markup=markup, parse_mode=bot_messages.PARSE_MODE
        )
        # Bind flow actions to the latest prompt, including when a reply keyboard
        # replaces inline buttons. Old messages must not control a newer draft.
        if bind_prompt and markup is not None and sent.get("message_id") is not None:
            session = session_service.load_session(chat_id)
            if session is not None:
                previous = session.get("prompt_message_id")
                session["prompt_message_id"] = sent["message_id"]
                session_service.save_session(chat_id, session)
                if previous is not None:
                    _best_effort(client.edit_message_reply_markup, chat_id, previous, None)
        return True
    except TelegramError as exc:
        logger.warning("Failed to send message (%s)", type(exc).__name__)
        return False


def _discard(chat_id: int, session: dict | None) -> None:
    if session and session.get("image_key"):
        try:
            storage_service.get_storage().delete_object(session["image_key"])
        except Exception:
            pass
    session_service.delete_session(chat_id)


def _intent(inc: Incoming) -> str | None:
    if inc.text is None:
        return None

    raw = inc.text.strip()
    if not raw:
        return None

    if raw.startswith("/"):
        first_word = raw.split()[0]
        cmd = first_word.split("@")[0].lower()
        if cmd == "/start":
            return "start"
        if cmd in ("/new", "/report"):
            return "new"
        if cmd == "/help":
            return "help"
        if cmd == "/cancel":
            return "cancel"
        if cmd == "/status":
            return "status"
        if cmd == "/mycomplaints":
            return "mine"
        return "help"

    cf = raw.casefold()
    if cf in ("raise a complaint", "lodge complaint", "📝 report a problem", "report a problem"):
        return "new"
    if cf in ("track complaint", "🔎 track", "track"):
        return "track"
    if cf in ("my complaints", "📋 my reports", "my reports"):
        return "mine"
    if cf in ("✖ cancel", "cancel"):
        return "cancel"

    return None


def _reply_status(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    raw_code: str,
    now: datetime,
) -> None:
    citizen = citizen_service.get_or_create_citizen(
        db, inc.chat_id, inc.username, inc.first_name
    )
    norm_code = citizen_service.normalize_tracking_code(raw_code)
    complaint = citizen_service.find_citizen_complaint(
        db, citizen.id, norm_code
    )
    if complaint is None:
        _say(client, inc.chat_id, bot_messages.MSG_STATUS_NOT_FOUND)
    else:
        _say(client, inc.chat_id, bot_messages.format_status(complaint, now))


def _describe_location(db: Session, latitude: float, longitude: float) -> str:
    try:
        name = geocode_service.reverse_geocode(latitude, longitude)
        if name:
            return name

        zone_id = complaint_service.find_zone_id(db, latitude, longitude)
        if zone_id is not None:
            zone = db.get(Zone, zone_id)
            if zone is not None and zone.name:
                return zone.name

        return "Pinned location"
    except Exception as exc:
        logger.warning("Failed to describe location (%s)", type(exc).__name__)
        return "Pinned location"


def _category_details(category: str) -> tuple[str, int]:
    if category in CATEGORIES:
        info = CATEGORIES[category]
        return info.department_name, info.sla_hours
    return bot_messages.category_meta(category)


def _delete_session_image(session: dict[str, Any] | None) -> None:
    if session and session.get("image_key"):
        try:
            storage_service.get_storage().delete_object(session["image_key"])
        except Exception:
            pass
        session["image_key"] = None


def _reset_to_awaiting_input(session: dict[str, Any]) -> None:
    _delete_session_image(session)
    session["state"] = session_service.State.AWAITING_INPUT.value
    session["input_type"] = None
    session["category"] = None
    session["confidence"] = None
    session["source"] = None
    session["description"] = None
    session["latitude"] = None
    session["longitude"] = None
    session["address"] = None
    session["needs_review"] = False
    session["evidence_photo_file_id"] = None


def _show_summary(
    client: TelegramClient,
    chat_id: int,
    session: dict[str, Any],
    now: datetime,
) -> None:
    category = session.get("category", "")
    address = session.get("address") or "Pinned location"
    description = session.get("description")
    has_photo = bool(session.get("image_key"))
    _, sla_hours = _category_details(category)

    supporting_photo: bool | None = None
    if session.get("source") == "text":
        supporting_photo = bool(session.get("evidence_photo_file_id") or session.get("image_key"))

    text = bot_messages.format_summary(
        category=category,
        location_text=address,
        when=now,
        description=description,
        has_photo=has_photo,
        sla_hours=sla_hours,
        supporting_photo=supporting_photo,
    )
    _say(client, chat_id, text, markup=bot_messages.summary_keyboard())


def _needs_photo(session: dict) -> bool:
    category = CATEGORIES.get(session.get("category"))
    return bool(category and category.input_type == "image"
                and not (session.get("image_key") or session.get("evidence_photo_file_id")))


def _prompt_current(client: TelegramClient, chat_id: int, session: dict, now: datetime) -> None:
    state = session.get("state")
    if session.get("restart_pending"):
        _say(client, chat_id, bot_messages.MSG_DRAFT_EXISTS, bot_messages.draft_keyboard())
    elif state == session_service.State.SUMMARY:
        _show_summary(client, chat_id, session, now)
    elif state in (session_service.State.AWAITING_LOCATION, session_service.State.EDITING_LOCATION):
        _say(client, chat_id, bot_messages.MSG_ASK_LOCATION, bot_messages.location_reply_keyboard())
        if state == session_service.State.EDITING_LOCATION:
            _say(client, chat_id, "Or tap Back to keep the saved location.",
                 bot_messages.back_keyboard())
    elif state == session_service.State.AWAITING_EVIDENCE:
        if _needs_photo(session):
            _say(client, chat_id, bot_messages.MSG_REQUIRED_PHOTO, bot_messages.cancel_keyboard())
        else:
            _say(client, chat_id, bot_messages.MSG_EVIDENCE_REMINDER,
                 bot_messages.evidence_keyboard())
    elif state == session_service.State.CHOOSING_CATEGORY:
        _say(client, chat_id, bot_messages.MSG_CHOOSE_CATEGORY, bot_messages.category_keyboard())
    elif state == session_service.State.EDITING_DESCRIPTION:
        _say(client, chat_id, bot_messages.MSG_EDIT_DESCRIPTION, bot_messages.back_keyboard())
    elif state == session_service.State.EDITING_PHOTO:
        _say(client, chat_id, bot_messages.MSG_EDIT_PHOTO, bot_messages.back_keyboard())
    else:
        _say(client, chat_id, bot_messages.MSG_NEW_REPORT, bot_messages.cancel_keyboard())


def _begin_report(client: TelegramClient, chat_id: int, session: dict | None) -> None:
    if session and session.get("state") in _VALID_STATES:
        session["restart_pending"] = True
        session_service.save_session(chat_id, session)
        _say(client, chat_id, bot_messages.MSG_DRAFT_EXISTS, bot_messages.draft_keyboard())
        return
    _discard(chat_id, session)
    session_service.save_session(chat_id, session_service.new_session())
    _say(client, chat_id, bot_messages.MSG_NEW_REPORT, bot_messages.cancel_keyboard())


def _apply_location(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    session: dict[str, Any],
    now: datetime,
) -> None:
    lat = inc.latitude
    lng = inc.longitude
    if lat is None or lng is None or not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        _say(client, inc.chat_id, bot_messages.MSG_LOCATION_NOT_EXPECTED)
        return

    session["latitude"] = lat
    session["longitude"] = lng
    session["address"] = _describe_location(db, lat, lng)
    session.pop("return_state", None)
    session["state"] = session_service.State.SUMMARY.value
    session_service.save_session(inc.chat_id, session)

    _say(
        client,
        inc.chat_id,
        bot_messages.MSG_LOCATION_RECEIVED,
        markup=main_menu_keyboard(),
    )
    _show_summary(client, inc.chat_id, session, now)


def _submit(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    session: dict[str, Any],
    now: datetime,
    commit: Any,
) -> None:
    category = session.get("category")
    latitude = session.get("latitude")
    longitude = session.get("longitude")
    if category is None or latitude is None or longitude is None:
        session_service.delete_session(inc.chat_id)
        _say(client, inc.chat_id, bot_messages.MSG_EXPIRED)
        return

    if _needs_photo(session):
        session["state"] = session_service.State.AWAITING_EVIDENCE.value
        session_service.save_session(inc.chat_id, session)
        _prompt_current(client, inc.chat_id, session, now)
        return

    settings = get_settings()
    uploaded_evidence_key: str | None = None

    try:
        evidence_file_id = session.get("evidence_photo_file_id")
        if evidence_file_id and not session.get("image_key"):
            data = client.get_file_bytes(
                evidence_file_id, settings.max_upload_bytes
            )
            image = image_service.validate_image(
                data, max_bytes=settings.max_upload_bytes
            )
            uploaded_evidence_key = (
                f"complaints/{uuid.uuid4()}/photo.{image.extension}"
            )
            storage_service.get_storage().put_object(
                uploaded_evidence_key, data, image.content_type
            )
            session["image_key"] = uploaded_evidence_key

        citizen = citizen_service.get_or_create_citizen(
            db, inc.chat_id, inc.username, inc.first_name
        )
        complaint = complaint_service.create_complaint(
            db,
            citizen_id=citizen.id,
            category=category,
            description=session.get("description"),
            image_object_key=session.get("image_key"),
            latitude=latitude,
            longitude=longitude,
            ai_confidence=session.get("confidence"),
            ai_classification_source=session.get("source"),
            now=now,
        )

        source = session.get("source")
        confidence = session.get("confidence")
        needs_review = session.get("needs_review", False)
        if source in ("image", "text") and (
            (confidence is not None and confidence < settings.ai_confidence_threshold)
            or needs_review
        ):
            triage_service.create_triage_entry(
                db,
                complaint,
                session["category"],
                session["confidence"],
            )

        assignment_service.assign_complaint(db, complaint.id, now=now)
        commit()
    except Exception as exc:
        db.rollback()
        if uploaded_evidence_key:
            try:
                storage_service.get_storage().delete_object(uploaded_evidence_key)
            except Exception:
                pass
        logger.warning("Failed to submit complaint (%s)", type(exc).__name__)
        _say(client, inc.chat_id, bot_messages.MSG_SAVE_FAILED)
        return

    dept, sla_hours = _category_details(category)
    session_service.delete_session(inc.chat_id)
    _strip_buttons(client, inc)
    _say(
        client,
        inc.chat_id,
        bot_messages.format_submitted(
            complaint.tracking_code,
            department=dept,
            sla_hours=sla_hours,
        ),
        markup=main_menu_keyboard(),
    )


def _handle_callback(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    now: datetime,
    commit: Any,
) -> None:
    session = session_service.load_session(inc.chat_id)
    data = inc.callback_data or ""

    if data.startswith("expiry:"):
        _strip_buttons(client, inc)
        if session is None:
            _say(client, inc.chat_id, bot_messages.MSG_EXPIRED)
            return
        parts = data.split(":")
        if (
            len(parts) != 3
            or parts[1] not in ("continue", "discard")
            or parts[2] != session.get("expiry_reminder_token")
        ):
            _say(client, inc.chat_id, bot_messages.MSG_STALE_BUTTON)
            return
        if parts[1] == "discard":
            _discard(inc.chat_id, session)
            _say(client, inc.chat_id, bot_messages.MSG_CANCELLED, main_menu_keyboard())
        else:
            session.pop("restart_pending", None)
            session_service.save_session(inc.chat_id, session)
            _prompt_current(client, inc.chat_id, session, now)
        return

    if data == "menu:new":
        _begin_report(client, inc.chat_id, session)
        return

    if data == "menu:track":
        _say(client, inc.chat_id, bot_messages.MSG_TRACK_PROMPT)
        return

    if data == "menu:mine":
        citizen = citizen_service.get_or_create_citizen(
            db, inc.chat_id, inc.username, inc.first_name
        )
        recent = citizen_service.list_recent_complaints(
            db, citizen.id, limit=5
        )
        _say(
            client,
            inc.chat_id,
            bot_messages.format_my_complaints(recent),
            markup=bot_messages.reports_keyboard(recent),
            bind_prompt=False,
        )
        return

    if data.startswith("trk:"):
        raw_code = data[4:].strip()
        if not raw_code:
            _say(client, inc.chat_id, bot_messages.MSG_TRACK_PROMPT)
            return
        _reply_status(db, client, inc, raw_code, now)
        return

    if (
        session is not None
        and data.startswith(("flow:", "evi:", "sub:", "edit:", "category:", "draft:"))
        and session.get("prompt_message_id") is not None
        and inc.message_id != session["prompt_message_id"]
    ):
        _strip_buttons(client, inc)
        _say(client, inc.chat_id, bot_messages.MSG_STALE_BUTTON)
        return

    if data == "flow:cancel":
        _strip_buttons(client, inc)
        _discard(inc.chat_id, session)
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_CANCELLED,
            markup=main_menu_keyboard(),
        )
        return

    if data in ("flow:retry_photo", "flow:retry_text"):
        if session and session.get("state") == session_service.State.SUMMARY:
            _say(client, inc.chat_id, bot_messages.MSG_STALE_BUTTON)
            return
        _strip_buttons(client, inc)
        if session is None or session.get("state") not in _VALID_STATES:
            if session is not None:
                _discard(inc.chat_id, session)
            fresh = session_service.new_session()
            session_service.save_session(inc.chat_id, fresh)
        else:
            _reset_to_awaiting_input(session)
            session_service.save_session(inc.chat_id, session)
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_NEW_REPORT,
            markup=bot_messages.cancel_keyboard(),
        )
        return

    if session is None or session.get("state") not in _VALID_STATES:
        if session is not None:
            _discard(inc.chat_id, session)
        _strip_buttons(client, inc)
        _say(client, inc.chat_id, bot_messages.MSG_EXPIRED)
        return

    state = session.get("state")

    if data in ("draft:continue", "draft:discard") and session.get("restart_pending"):
        session.pop("restart_pending")
        if data == "draft:discard":
            _discard(inc.chat_id, session)
            _begin_report(client, inc.chat_id, None)
        else:
            session_service.save_session(inc.chat_id, session)
            _prompt_current(client, inc.chat_id, session, now)
        return

    if session.get("restart_pending"):
        _prompt_current(client, inc.chat_id, session, now)
        return

    edit_states = {
        "edit:description": session_service.State.EDITING_DESCRIPTION,
        "edit:photo": session_service.State.EDITING_PHOTO,
        "edit:location": session_service.State.EDITING_LOCATION,
        "edit:category": session_service.State.CHOOSING_CATEGORY,
    }
    if data in edit_states:
        allowed = state == session_service.State.SUMMARY or (
            data == "edit:category" and session.get("category")
            and state in (session_service.State.AWAITING_EVIDENCE,
                          session_service.State.AWAITING_LOCATION)
        )
        if allowed:
            session["return_state"] = state
            session["state"] = edit_states[data].value
            session_service.save_session(inc.chat_id, session)
        _prompt_current(client, inc.chat_id, session, now)
        return

    if data == "edit:back" and session.get("return_state"):
        session["state"] = session.pop("return_state")
        session_service.save_session(inc.chat_id, session)
        if state == session_service.State.EDITING_LOCATION:
            _say(client, inc.chat_id, "📍 Saved location kept.", main_menu_keyboard())
        _prompt_current(client, inc.chat_id, session, now)
        return

    if data.startswith("category:") and state == session_service.State.CHOOSING_CATEGORY:
        choice = data.partition(":")[2]
        names = list(CATEGORIES)
        if not choice.isdigit() or int(choice) >= len(names):
            _prompt_current(client, inc.chat_id, session, now)
            return
        session["category"] = names[int(choice)]
        session["needs_review"] = True
        session["confidence"] = 0.0
        previous = session.pop("return_state", session_service.State.AWAITING_LOCATION.value)
        if _needs_photo(session):
            session["state"] = session_service.State.AWAITING_EVIDENCE.value
        elif previous == session_service.State.SUMMARY:
            session["state"] = previous
        elif session.get("image_key") or session.get("evidence_photo_file_id"):
            session["state"] = session_service.State.AWAITING_LOCATION.value
        else:
            session["state"] = session_service.State.AWAITING_EVIDENCE.value
        session_service.save_session(inc.chat_id, session)
        _prompt_current(client, inc.chat_id, session, now)
        return

    if data == "flow:confirm":
        if state == session_service.State.AWAITING_LOCATION:
            _strip_buttons(client, inc)
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_ASK_LOCATION,
                markup=bot_messages.location_reply_keyboard(),
            )
            return
        if state == session_service.State.AWAITING_EVIDENCE:
            _strip_buttons(client, inc)
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_ASK_EVIDENCE,
                markup=bot_messages.evidence_keyboard(),
            )
            return
        _prompt_current(client, inc.chat_id, session, now)
        return

    if data == "flow:rewrite":
        if state not in (
            session_service.State.AWAITING_EVIDENCE,
            session_service.State.AWAITING_INPUT,
        ):
            _prompt_current(client, inc.chat_id, session, now)
            return
        _strip_buttons(client, inc)
        _reset_to_awaiting_input(session)
        session_service.save_session(inc.chat_id, session)
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_NEW_REPORT,
            markup=bot_messages.cancel_keyboard(),
        )
        return

    if data == "sub:yes":
        if state != session_service.State.SUMMARY:
            _prompt_current(client, inc.chat_id, session, now)
            return
        _submit(db, client, inc, session, now, commit)
        return

    if data == "sub:no":
        if state != session_service.State.SUMMARY:
            _prompt_current(client, inc.chat_id, session, now)
            return
        _strip_buttons(client, inc)
        _discard(inc.chat_id, session)
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_CANCELLED,
            markup=main_menu_keyboard(),
        )
        return

    if data == "evi:add":
        if state != session_service.State.AWAITING_EVIDENCE:
            _prompt_current(client, inc.chat_id, session, now)
            return
        _say(client, inc.chat_id, "📷 Please send the photo now.")
        return

    if data == "evi:skip":
        if _needs_photo(session):
            _prompt_current(client, inc.chat_id, session, now)
            return
        if state != session_service.State.AWAITING_EVIDENCE:
            _prompt_current(client, inc.chat_id, session, now)
            return
        _strip_buttons(client, inc)
        session["state"] = session_service.State.AWAITING_LOCATION.value
        session_service.save_session(inc.chat_id, session)
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_ASK_LOCATION,
            markup=bot_messages.location_reply_keyboard(),
        )
        return

    _prompt_current(client, inc.chat_id, session, now)


def _handle_message_in_state(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    session: dict[str, Any],
    now: datetime,
    commit: Any,
) -> None:
    state = session.get("state")

    if state in (session_service.State.AWAITING_EVIDENCE, session_service.State.EDITING_PHOTO):
        if inc.photo_file_id is not None:
            settings = get_settings()
            _typing(client, inc.chat_id)
            if (
                inc.photo_file_size is not None
                and inc.photo_file_size > settings.max_upload_bytes
            ):
                _say(client, inc.chat_id, bot_messages.MSG_PHOTO_TOO_LARGE)
                return

            try:
                data = client.get_file_bytes(
                    inc.photo_file_id, settings.max_upload_bytes
                )
            except TelegramError as exc:
                if "too large" in str(exc).lower():
                    _say(client, inc.chat_id, bot_messages.MSG_PHOTO_TOO_LARGE)
                else:
                    _say(client, inc.chat_id, bot_messages.MSG_PHOTO_DOWNLOAD_FAILED)
                return

            try:
                image = image_service.validate_image(
                    data, max_bytes=settings.max_upload_bytes
                )
            except image_service.ImageRejected as exc:
                _say(client, inc.chat_id, str(exc))
                return

            verdict = nsfw_check_service.check_image(data)
            if not verdict.allowed:
                _say(client, inc.chat_id, bot_messages.MSG_IMAGE_REJECTED)
                return

            if state == session_service.State.EDITING_PHOTO:
                key = f"complaints/{uuid.uuid4()}/photo.{image.extension}"
                try:
                    storage_service.get_storage().put_object(key, data, image.content_type)
                except storage_service.StorageError:
                    _say(client, inc.chat_id, bot_messages.MSG_STORAGE_DOWN)
                    return
                _delete_session_image(session)
                session["image_key"] = key
                session["evidence_photo_file_id"] = None
                session["needs_review"] = True
                session["state"] = session.pop("return_state", session_service.State.SUMMARY.value)
            else:
                session["evidence_photo_file_id"] = inc.photo_file_id
                session["state"] = (
                    session_service.State.SUMMARY.value
                    if session.get("latitude") is not None and session.get("longitude") is not None
                    else session_service.State.AWAITING_LOCATION.value
                )
            session_service.save_session(inc.chat_id, session)
            _prompt_current(client, inc.chat_id, session, now)
            return

        _prompt_current(client, inc.chat_id, session, now)
        return

    if state == session_service.State.EDITING_DESCRIPTION:
        text = (inc.text or "").strip()
        if 5 <= len(text) <= 1000:
            session["description"] = text
            session["state"] = session.pop("return_state", session_service.State.SUMMARY.value)
            session_service.save_session(inc.chat_id, session)
        _prompt_current(client, inc.chat_id, session, now)
        return

    if state in (session_service.State.AWAITING_LOCATION, session_service.State.EDITING_LOCATION):
        if inc.latitude is not None and inc.longitude is not None:
            _apply_location(db, client, inc, session, now)
            return
        if state == session_service.State.EDITING_LOCATION:
            _prompt_current(client, inc.chat_id, session, now)
            return
        _say(
            client,
            inc.chat_id,
            bot_messages.MSG_LOCATION_NOT_EXPECTED,
            markup=bot_messages.location_reply_keyboard(),
        )
        return

    if state == session_service.State.SUMMARY:
        if inc.latitude is not None and inc.longitude is not None:
            _apply_location(db, client, inc, session, now)
            return

        if inc.text is not None:
            trimmed = inc.text.strip()
            if len(trimmed) >= 5:
                session["description"] = trimmed[:1000]
                session_service.save_session(inc.chat_id, session)
                _show_summary(client, inc.chat_id, session, now)
                return
            _say(client, inc.chat_id, bot_messages.MSG_TEXT_TOO_SHORT)
            return

        if inc.photo_file_id is not None:
            _prompt_current(client, inc.chat_id, session, now)
            return

        _prompt_current(client, inc.chat_id, session, now)
        return

    _prompt_current(client, inc.chat_id, session, now)


def _handle_new_input(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    session: dict | None,
) -> None:
    settings = get_settings()

    if inc.photo_file_id is not None:
        _typing(client, inc.chat_id)
        if (
            inc.photo_file_size is not None
            and inc.photo_file_size > settings.max_upload_bytes
        ):
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_PHOTO_TOO_LARGE,
                markup=bot_messages.retry_photo_keyboard(),
            )
            return

        try:
            data = client.get_file_bytes(
                inc.photo_file_id, settings.max_upload_bytes
            )
        except TelegramError as exc:
            if "too large" in str(exc).lower():
                _say(
                    client,
                    inc.chat_id,
                    bot_messages.MSG_PHOTO_TOO_LARGE,
                    markup=bot_messages.retry_photo_keyboard(),
                )
            else:
                _say(
                    client,
                    inc.chat_id,
                    bot_messages.MSG_PHOTO_DOWNLOAD_FAILED,
                    markup=bot_messages.retry_photo_keyboard(),
                )
            return

        try:
            image = image_service.validate_image(
                data, max_bytes=settings.max_upload_bytes
            )
        except image_service.ImageRejected as exc:
            _say(
                client,
                inc.chat_id,
                str(exc),
                markup=bot_messages.retry_photo_keyboard(),
            )
            return

        verdict = nsfw_check_service.check_image(data)
        if not verdict.allowed:
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_IMAGE_REJECTED,
                markup=bot_messages.retry_photo_keyboard(),
            )
            return

        try:
            prediction = classification_service.classify_image(data, hint=inc.caption)
        except classification_service.ImageNotAccepted:
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_IMAGE_UNCLEAR,
                markup=bot_messages.retry_photo_keyboard(),
            )
            return

        if session is None:
            session = session_service.new_session()

        _delete_session_image(session)

        key = f"complaints/{uuid.uuid4()}/photo.{image.extension}"
        try:
            storage_service.get_storage().put_object(
                key, data, image.content_type
            )
        except storage_service.StorageError:
            _say(client, inc.chat_id, bot_messages.MSG_STORAGE_DOWN)
            return

        caption = (
            inc.caption.strip()[:1000]
            if inc.caption and inc.caption.strip()
            else None
        )
        session["description"] = caption
        session["input_type"] = "image"
        session["source"] = "image"
        session["image_key"] = key
        session["needs_review"] = prediction.needs_review
        session["category"] = prediction.category
        session["confidence"] = prediction.confidence
        session["state"] = session_service.State.AWAITING_LOCATION.value
        session_service.save_session(inc.chat_id, session)

        dept, _ = _category_details(prediction.category)
        msg = bot_messages.format_photo_understood(
            prediction.category,
            department=dept,
            confident=classification_service.is_confident(prediction),
        )
        _say(
            client,
            inc.chat_id,
            msg,
            markup=bot_messages.photo_understood_keyboard(),
        )
    elif inc.text is not None:
        _typing(client, inc.chat_id)
        text = inc.text.strip()
        if len(text) < 5:
            _say(client, inc.chat_id, bot_messages.MSG_TEXT_TOO_SHORT)
            return

        try:
            prediction = classification_service.classify_text(text)
            if getattr(prediction, "out_of_scope", False):
                _say(
                    client,
                    inc.chat_id,
                    bot_messages.MSG_TEXT_OUT_OF_SCOPE,
                    markup=bot_messages.out_of_scope_keyboard(),
                )
                return
        except classification_service.TextOutOfScope:
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_TEXT_OUT_OF_SCOPE,
                markup=bot_messages.out_of_scope_keyboard(),
            )
            return

        if session is None:
            session = session_service.new_session()

        _delete_session_image(session)
        session["description"] = text[:1000]
        session["input_type"] = "text"
        session["source"] = "text"
        session["image_key"] = None
        session["evidence_photo_file_id"] = None
        session["needs_review"] = prediction.needs_review
        session["category"] = prediction.category
        session["confidence"] = prediction.confidence
        session["state"] = session_service.State.AWAITING_EVIDENCE.value
        session_service.save_session(inc.chat_id, session)

        dept, _ = _category_details(prediction.category)
        msg = bot_messages.format_text_understood(
            prediction.category,
            department=dept,
            confident=classification_service.is_confident(prediction),
        )
        _say(
            client,
            inc.chat_id,
            msg,
            markup=bot_messages.text_understood_keyboard(),
        )
    else:
        return


def handle_update(
    db: Session,
    client: TelegramClient,
    inc: Incoming,
    now: datetime | None = None,
    commit: Any = None,
) -> None:
    logger.info("Handling update %s (kind=%s)", inc.update_id, inc.kind)

    if now is None:
        now = datetime.now(UTC)
    if commit is None:
        commit = db.commit

    # (1) Callback updates
    if inc.kind == "callback":
        if inc.callback_id:
            _best_effort(client.answer_callback, inc.callback_id)
        _handle_callback(db, client, inc, now, commit)
        return

    # (2) A message whose _intent is not None
    intent = _intent(inc)
    if intent is not None:
        session = session_service.load_session(inc.chat_id)

        if intent == "start":
            if session:
                _begin_report(client, inc.chat_id, session)
                return
            _discard(inc.chat_id, session)
            _say(
                client,
                inc.chat_id,
                bot_messages.WELCOME_TEXT,
                markup=main_menu_keyboard(),
            )
            return

        if intent == "new":
            _begin_report(client, inc.chat_id, session)
            return

        if intent == "help":
            _say(client, inc.chat_id, bot_messages.HELP_TEXT)
            return

        if intent == "cancel":
            _discard(inc.chat_id, session)
            _say(
                client,
                inc.chat_id,
                bot_messages.MSG_CANCELLED,
                markup=main_menu_keyboard(),
            )
            return

        if intent == "track":
            _say(client, inc.chat_id, bot_messages.MSG_TRACK_PROMPT)
            return

        if intent == "status":
            tokens = inc.text.split() if inc.text else []
            if len(tokens) < 2 or not tokens[1].strip():
                _say(client, inc.chat_id, bot_messages.MSG_STATUS_USAGE)
                return
            _reply_status(db, client, inc, tokens[1].strip(), now)
            return

        if intent == "mine":
            citizen = citizen_service.get_or_create_citizen(
                db, inc.chat_id, inc.username, inc.first_name
            )
            recent = citizen_service.list_recent_complaints(
                db, citizen.id, limit=5
            )
            _say(
                client,
                inc.chat_id,
                bot_messages.format_my_complaints(recent),
                markup=bot_messages.reports_keyboard(recent),
                bind_prompt=False,
            )
            return

    # (3) Other messages
    has_photo = inc.photo_file_id is not None
    has_text = bool(inc.text and inc.text.strip())
    has_location = inc.latitude is not None and inc.longitude is not None

    session = session_service.load_session(inc.chat_id)

    # Discard sessions with legacy or unknown states
    if session is not None and session.get("state") not in _VALID_STATES:
        _discard(inc.chat_id, session)
        _say(client, inc.chat_id, bot_messages.MSG_EXPIRED)
        return

    # Tracking is read-only and works at every step without overwriting the draft.
    if has_text and TRACKING_CODE.fullmatch(inc.text.strip()):
        _reply_status(db, client, inc, inc.text.strip(), now)
        return

    if session and session.get("restart_pending"):
        _prompt_current(client, inc.chat_id, session, now)
        return

    # In AWAITING_EVIDENCE, handle any incoming message (photo advances, non-photo gets reminder)
    if (
        session is not None
        and session.get("state") == session_service.State.AWAITING_EVIDENCE
    ):
        _handle_message_in_state(db, client, inc, session, now, commit)
        return

    if not (has_photo or has_text or has_location):
        _prompt_current(client, inc.chat_id, session or session_service.new_session(), now)
        return

    if session is None:
        if has_photo or has_text:
            _handle_new_input(db, client, inc, session)
            return
        if has_location:
            _say(client, inc.chat_id, bot_messages.MSG_EXPIRED)
            return
        return

    state = session.get("state")
    if state == session_service.State.AWAITING_INPUT:
        if has_photo or has_text:
            _handle_new_input(db, client, inc, session)
            return
        _prompt_current(client, inc.chat_id, session, now)
        return

    if state in (
        session_service.State.AWAITING_LOCATION,
        session_service.State.SUMMARY,
        session_service.State.EDITING_DESCRIPTION,
        session_service.State.EDITING_PHOTO,
        session_service.State.EDITING_LOCATION,
        session_service.State.CHOOSING_CATEGORY,
    ):
        _handle_message_in_state(db, client, inc, session, now, commit)
        return
