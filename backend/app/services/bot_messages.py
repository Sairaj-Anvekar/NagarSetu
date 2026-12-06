from __future__ import annotations

import html
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

from app.core.categories import CATEGORIES
from app.services.telegram_api import inline_keyboard, main_menu_keyboard

__all__ = [
    "IST",
    "PARSE_MODE",
    "HELP_TEXT",
    "MSG_ASK_EVIDENCE",
    "MSG_ASK_LOCATION",
    "MSG_CANCELLED",
    "MSG_EVIDENCE_REMINDER",
    "MSG_EXPIRED",
    "MSG_GENERIC_ERROR",
    "MSG_IMAGE_REJECTED",
    "MSG_IMAGE_UNCLEAR",
    "MSG_LOCATION_NOT_EXPECTED",
    "MSG_LOCATION_RECEIVED",
    "MSG_NEW_REPORT",
    "MSG_OUTSIDE_SERVICE_AREA",
    "MSG_PHOTO_DOWNLOAD_FAILED",
    "MSG_PHOTO_TOO_LARGE",
    "MSG_SAVE_FAILED",
    "MSG_STATUS_NOT_FOUND",
    "MSG_STATUS_USAGE",
    "MSG_STORAGE_DOWN",
    "MSG_TEXT_OUT_OF_SCOPE",
    "MSG_TEXT_TOO_SHORT",
    "MSG_TRACK_PROMPT",
    "MSG_USE_BUTTONS",
    "WELCOME_TEXT",
    "cancel_keyboard",
    "category_meta",
    "escape_text",
    "evidence_keyboard",
    "format_completion",
    "format_detected",
    "format_eta",
    "format_ist",
    "format_my_complaints",
    "format_photo_understood",
    "format_status",
    "format_submitted",
    "format_summary",
    "format_target",
    "format_text_understood",
    "location_reply_keyboard",
    "main_menu_keyboard",
    "out_of_scope_keyboard",
    "photo_understood_keyboard",
    "receipt_keyboard",
    "retry_photo_keyboard",
    "summary_keyboard",
    "text_understood_keyboard",
    "welcome_keyboard",
]

IST = timezone(timedelta(hours=5, minutes=30))
PARSE_MODE = "HTML"

_STATUS_DOTS = {
    "Submitted": "🟡",
    "In-Progress": "🔵",
    "Completed": "🟢",
}

WELCOME_TEXT = (
    "🏛 <b>NagarSetu</b>\n"
    "Solapur's Smart Civic Grievance Desk\n\n"
    "Spotted garbage, potholes, waterlogging, or a broken streetlight?\n"
    "Send a photo or short description and I'll route it straight to the right department."
)

HELP_TEXT = (
    "ℹ️ <b>How NagarSetu helps</b>\n\n"
    "📝 <b>Raise a Complaint</b> — submit a civic issue\n"
    "📋 <b>My Reports</b> — view your recent reports and tap one to check its current status\n\n"
    "Commands: /status CODE, /mycomplaints, /cancel"
)

MSG_NEW_REPORT = (
    "📝 <b>New Report</b>  ●○○○\n\n"
    "Send a <b>photo</b> for:\n"
    "• Garbage · Potholes · Waterlogging\n\n"
    "Or send a <b>message</b> for:\n"
    "• Streetlight · Encroachment · Stray animals"
)

MSG_TRACK_PROMPT = "🔎 Send me your tracking ID, for example <b>GRV-2026-AB12</b>."

MSG_ASK_EVIDENCE = (
    "📸 <b>Add a photo?</b>  ●●○○\n\n"
    "A supporting photo helps the field team locate and resolve the problem faster, "
    "or you can skip."
)

MSG_EVIDENCE_REMINDER = (
    "📸 <b>Add a photo?</b>  ●●○○\n\n"
    "Please send a photo now, or tap <b>Skip ➜</b>."
)

MSG_ASK_LOCATION = (
    "📍 <b>Where is it?</b>  ●●●○\n\n"
    "Share the location using the <b>📍 Share location</b> button below, or tap <b>✖ Cancel</b>."
)

MSG_LOCATION_RECEIVED = "📍 Got it! Location saved."

MSG_OUTSIDE_SERVICE_AREA = (
    "🗺 That spot is outside our service area. Please share a location inside Solapur."
)

MSG_EXPIRED = (
    "⏱ <b>Report timed out</b>\n"
    "Nothing was saved. Tap Raise a Complaint to start again."
)

MSG_EXPIRING = (
    "<b>Would you like to continue your complaint?</b>\n\n"
    "Your complaint has not been submitted. Resume within <b>2 minutes</b> "
    "to keep your progress."
)

MSG_USE_BUTTONS = "👆 Please use the buttons, or send a photo or text."
MSG_STALE_BUTTON = "This button belongs to an earlier step. Please use the latest report prompt."
MSG_DRAFT_EXISTS = "You have an unfinished report. Continue it, or discard it and start again?"
MSG_EDIT_DESCRIPTION = "✍️ Send the updated description (5–1000 characters), or tap Back."
MSG_EDIT_PHOTO = "📷 Send a replacement photo, or tap Back to keep the current photo."
MSG_CHOOSE_CATEGORY = "🗂 Choose the category that best matches the problem, or tap Back."
MSG_REQUIRED_PHOTO = "📷 This category needs a photo. Please send one showing the problem."

MSG_CANCELLED = (
    "🛑 <b>Cancelled</b>\n"
    "Nothing was saved."
)

MSG_PHOTO_DOWNLOAD_FAILED = (
    "⚠️ I couldn't download your photo. Please try sending it again."
)

MSG_PHOTO_TOO_LARGE = "⚠️ That photo is too large. Please send a smaller one."

MSG_IMAGE_REJECTED = (
    "📷 <b>Hmm, I can't see the problem clearly</b>\n\n"
    "Please send a clear photo showing the civic issue."
)

MSG_IMAGE_UNCLEAR = (
    "📷 <b>Hmm, I can't see the problem clearly</b>\n\n"
    "Try moving a little closer in good lighting and keep the issue centered in the frame."
)

MSG_STORAGE_DOWN = (
    "⚠️ Photo storage is busy right now. Please try again in a minute."
)

MSG_TEXT_TOO_SHORT = (
    "✏️ Please describe the problem in a few more words (at least 5 characters)."
)

MSG_TEXT_OUT_OF_SCOPE = (
    "🤔 <b>I couldn't match that</b>\n\n"
    "Messages can be used for:\n"
    "• Broken streetlights\n"
    "• Illegal encroachment\n"
    "• Stray animals &amp; pest issues\n\n"
    "For garbage, potholes or waterlogging, please send a photo."
)

MSG_SAVE_FAILED = (
    "⚠️ Something went wrong on our side while saving. "
    "Please tap <b>✅ Submit</b> again in a minute."
)

MSG_STATUS_USAGE = (
    "🔎 Send /status followed by your tracking ID, "
    "for example /status GRV-2026-AB12."
)

MSG_STATUS_NOT_FOUND = (
    "🔎 I couldn't find a report with that tracking ID on your account. "
    "Please check the ID and try again."
)

MSG_GENERIC_ERROR = "⚠️ Something went wrong on our side. Please try again in a minute."

MSG_LOCATION_NOT_EXPECTED = (
    "📍 <b>Where is it?</b>  ●●●○\n\n"
    "Please share the location using <b>📍 Share location</b> below, "
    "or tap <b>✖ Cancel</b>."
)


def escape_text(text: str) -> str:
    """Escape HTML special characters in user-provided text (<, >, &)."""
    return html.escape(text, quote=False)


def category_meta(category: str) -> tuple[str, int]:
    """Return (department_name, sla_hours) from the category table."""
    info = CATEGORIES.get(category)
    if info is None:
        return ("Municipal Department", 48)
    return (info.department_name, info.sla_hours)


def format_target(hours: int) -> str:
    if hours < 24:
        return "within 1 hour" if hours == 1 else f"within {hours} hours"
    if hours % 24 == 0:
        days = hours // 24
        return "within 1 day" if days == 1 else f"within {days} days"
    return f"within {hours} hours"


def format_eta(hours: int) -> str:
    return format_target(hours)


def format_ist(dt: datetime, *, date_only: bool = False) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    dt_ist = dt.astimezone(IST)
    if date_only:
        return dt_ist.strftime("%d %b %Y")
    return dt_ist.strftime("%d %b %Y, %I:%M %p") + " IST"


def _format_understood(
    header: str,
    category: str,
    department: str | None,
    confident: bool,
) -> str:
    dept = department or category_meta(category)[0]
    msg = (
        f"✅ <b>{header}</b>  ●○○○\n\n"
        f"Category: <b>{escape_text(category)}</b>\n"
        f"Handled by: {escape_text(dept)}"
    )
    if not confident:
        msg += "\n\n<i>I'm not fully sure, so an official will double-check it for you.</i>"
    return msg


def format_photo_understood(
    category: str,
    department: str | None = None,
    confident: bool = True,
) -> str:
    return _format_understood("Photo understood", category, department, confident)


def format_text_understood(
    category: str,
    department: str | None = None,
    confident: bool = True,
) -> str:
    return _format_understood("Message understood", category, department, confident)


def format_detected(
    category: str,
    confident: bool = True,
    department: str | None = None,
) -> str:
    return format_photo_understood(category, department=department, confident=confident)


def format_summary(
    category: str,
    location_text: str,
    when: datetime,
    description: str | None,
    has_photo: bool,
    sla_hours: int,
    supporting_photo: bool | None = None,
) -> str:
    if supporting_photo is not None:
        photo_status = "Attached" if supporting_photo else "None"
    else:
        photo_status = "Attached" if has_photo else "None"

    note_text = (
        escape_text(description.strip()[:200])
        if description and description.strip()
        else "None"
    )

    return (
        "🧾 <b>Review your report</b>  ●●●●\n\n"
        f"🗂 Category: <b>{escape_text(category)}</b>\n"
        f"📍 Location: {escape_text(location_text)}\n"
        f"📷 Photo: {photo_status}\n"
        f"💬 Note: {note_text}\n"
        f"🕒 Reported: {format_ist(when)}\n"
        f"⏳ Target: {format_target(sla_hours)}\n\n"
        "Want to add a note? Send a short message before tapping <b>✅ Submit</b>."
    )


def format_submitted(
    code: str,
    department: str | None = None,
    sla_hours: int | None = None,
) -> str:
    dept_line = escape_text(department) if department else "Municipal Department"
    target_line = format_target(sla_hours) if sla_hours is not None else "within 48 hours"
    return (
        "🎉 <b>Report submitted</b>\n\n"
        f"🎫 Tracking ID: <b>{escape_text(code)}</b>\n"
        f"🏢 Department: {dept_line}\n"
        f"⏳ Target: {target_line}\n"
        "📌 Status: Submitted\n\n"
        "Thank you, citizen! Together, we make Solapur better. 🙏"
    )


def format_completion(code: str, category: str, note: str) -> str:
    return (
        "✅ Good news! Your complaint has been resolved.\n\n"
        f"🎫 Code: {code}\n"
        f"🗂 Category: {category}\n"
        f"📝 Note from the field team: {note}\n\n"
        "Thank you for helping make Solapur better. 🙏"
    )


def format_status(complaint: SimpleNamespace | Any, now: Any = None) -> str:
    status_val = getattr(complaint.status, "value", complaint.status)
    status_label = "In Progress" if status_val == "In-Progress" else status_val
    status_dot = _STATUS_DOTS.get(status_val, "")

    lines = [
        f"<b>Report {escape_text(complaint.tracking_code)}</b>",
        "",
        f"{status_dot} <b>Current status: {escape_text(status_label)}</b>".strip(),
        "",
        f"Category: {escape_text(complaint.category)}",
        f"Reported: {format_ist(complaint.created_at, date_only=True)}",
        f"Target: {format_ist(complaint.sla_deadline, date_only=True)}",
    ]
    if status_val == "Completed" and getattr(complaint, "resolved_at", None):
        lines.append(f"Resolved: {format_ist(complaint.resolved_at)}")
    return "\n".join(lines)


def format_my_complaints(complaints: list[SimpleNamespace | Any]) -> str:
    if not complaints:
        return (
            "📭 You have not submitted any reports yet. "
            "Tap <b>Raise a Complaint</b> to start."
        )
    items = []
    for c in complaints:
        status_val = getattr(c.status, "value", c.status)
        dot = _STATUS_DOTS.get(status_val, "🟡")
        items.append(
            f"{dot} <b>{escape_text(c.tracking_code)}</b> — {escape_text(c.category)}"
        )
    return f"📋 <b>Your reports ({len(complaints)})</b>\n\n" + "\n".join(items)


def welcome_keyboard() -> dict:
    return inline_keyboard(
        [
            [("Raise a Complaint", "menu:new")],
            [("📋 My Reports", "menu:mine")],
        ]
    )


def cancel_keyboard() -> dict:
    return inline_keyboard(
        [
            [("✖ Cancel", "flow:cancel")],
        ]
    )


def photo_understood_keyboard() -> dict:
    return inline_keyboard(
        [
            [("✅ Yes, that's right", "flow:confirm")],
            [("That's not right", "edit:category")],
            [("🔁 Send another photo", "flow:retry_photo")],
        ]
    )


def retry_photo_keyboard() -> dict:
    return inline_keyboard(
        [
            [("🔁 Try again", "flow:retry_photo"), ("✖ Cancel", "flow:cancel")],
        ]
    )


def text_understood_keyboard() -> dict:
    return inline_keyboard(
        [
            [("✅ Yes, that's right", "flow:confirm")],
            [("That's not right", "edit:category")],
            [("✍️ Rewrite message", "flow:rewrite")],
        ]
    )


def out_of_scope_keyboard() -> dict:
    return inline_keyboard(
        [
            [("✍️ Describe again", "flow:retry_text"), ("✖ Cancel", "flow:cancel")],
        ]
    )


def evidence_keyboard() -> dict:
    return inline_keyboard(
        [
            [("📷 Add photo", "evi:add"), ("Skip ➜", "evi:skip")],
        ]
    )


def location_reply_keyboard() -> dict:
    return {
        "keyboard": [
            [{"text": "📍 Share location", "request_location": True}],
            [{"text": "✖ Cancel"}],
        ],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


def summary_keyboard() -> dict:
    return inline_keyboard(
        [
            [("✅ Submit", "sub:yes"), ("✖ Cancel", "sub:no")],
            [("Change location", "edit:location"), ("Edit description", "edit:description")],
            [("Replace photo", "edit:photo"), ("Change category", "edit:category")],
        ]
    )


def receipt_keyboard(code: str) -> dict:
    return inline_keyboard(
        [
            [("🔎 Track this report", f"trk:{code}")],
            [("Raise a Complaint", "menu:new")],
        ]
    )


def back_keyboard() -> dict:
    return inline_keyboard([[("Back", "edit:back")]])


def draft_keyboard() -> dict:
    return inline_keyboard([
        [("Continue draft", "draft:continue")],
        [("Discard and start again", "draft:discard")],
    ])


def category_keyboard() -> dict:
    return inline_keyboard(
        [[(name, f"category:{index}")] for index, name in enumerate(CATEGORIES)]
        + [[("Back", "edit:back")]]
    )


def reports_keyboard(complaints: list[Any]) -> dict:
    return inline_keyboard([
        [(c.tracking_code, f"trk:{c.tracking_code}")] for c in complaints
    ])
