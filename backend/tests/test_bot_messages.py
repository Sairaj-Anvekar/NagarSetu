from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx

from app.services import bot_messages
from app.services.telegram_api import TelegramClient


def test_message_constants_non_empty_and_v2_wording() -> None:
    constants = [
        bot_messages.WELCOME_TEXT,
        bot_messages.HELP_TEXT,
        bot_messages.MSG_NEW_REPORT,
        bot_messages.MSG_TRACK_PROMPT,
        bot_messages.MSG_ASK_EVIDENCE,
        bot_messages.MSG_EVIDENCE_REMINDER,
        bot_messages.MSG_ASK_LOCATION,
        bot_messages.MSG_LOCATION_RECEIVED,
        bot_messages.MSG_OUTSIDE_SERVICE_AREA,
        bot_messages.MSG_EXPIRED,
        bot_messages.MSG_USE_BUTTONS,
        bot_messages.MSG_CANCELLED,
        bot_messages.MSG_PHOTO_DOWNLOAD_FAILED,
        bot_messages.MSG_PHOTO_TOO_LARGE,
        bot_messages.MSG_IMAGE_REJECTED,
        bot_messages.MSG_IMAGE_UNCLEAR,
        bot_messages.MSG_STORAGE_DOWN,
        bot_messages.MSG_TEXT_TOO_SHORT,
        bot_messages.MSG_TEXT_OUT_OF_SCOPE,
        bot_messages.MSG_SAVE_FAILED,
        bot_messages.MSG_STATUS_USAGE,
        bot_messages.MSG_STATUS_NOT_FOUND,
        bot_messages.MSG_GENERIC_ERROR,
        bot_messages.MSG_LOCATION_NOT_EXPECTED,
    ]
    assert bot_messages.PARSE_MODE == "HTML"
    for text in constants:
        assert isinstance(text, str)
        assert len(text.strip()) > 0
        assert text.count("<b>") == text.count("</b>")
        assert text.count("<i>") == text.count("</i>")

    assert "🏛 <b>NagarSetu</b>" in bot_messages.WELCOME_TEXT
    assert "Solapur's Smart Civic Grievance Desk" in bot_messages.WELCOME_TEXT
    assert "📝 <b>New Report</b>  ●○○○" in bot_messages.MSG_NEW_REPORT
    assert "📸 <b>Add a photo?</b>  ●●○○" in bot_messages.MSG_ASK_EVIDENCE
    assert "📍 <b>Where is it?</b>  ●●●○" in bot_messages.MSG_ASK_LOCATION
    assert (
        bot_messages.MSG_OUTSIDE_SERVICE_AREA
        == "🗺 That spot is outside our service area. Please share a location inside Solapur."
    )
    assert "🤔 <b>I couldn't match that</b>" in bot_messages.MSG_TEXT_OUT_OF_SCOPE
    assert "for garbage, potholes or waterlogging, please send a photo." in (
        bot_messages.MSG_TEXT_OUT_OF_SCOPE.lower()
    )
    assert "Report timed out" in bot_messages.MSG_EXPIRED
    assert "Nothing was saved. Tap Raise a Complaint to start again." in bot_messages.MSG_EXPIRED
    assert "Cancelled" in bot_messages.MSG_CANCELLED
    assert "Nothing was saved." in bot_messages.MSG_CANCELLED
    assert (
        bot_messages.MSG_USE_BUTTONS
        == "👆 Please use the buttons, or send a photo or text."
    )
    assert (
        bot_messages.MSG_GENERIC_ERROR
        == "⚠️ Something went wrong on our side. Please try again in a minute."
    )


def test_msg_image_unclear_v2_and_no_class_names() -> None:
    assert "📷 <b>Hmm, I can't see the problem clearly</b>" in bot_messages.MSG_IMAGE_UNCLEAR
    lower = bot_messages.MSG_IMAGE_UNCLEAR.lower()
    assert "garbage" not in lower
    assert "pothole" not in lower
    assert "waterlogging" not in lower


def test_format_ist() -> None:
    dt = datetime(2026, 11, 10, 6, 30, tzinfo=UTC)
    assert bot_messages.format_ist(dt) == "10 Nov 2026, 12:00 PM IST"


def test_format_understood_photo_and_text_with_department() -> None:
    photo_ok = bot_messages.format_photo_understood(
        "Potholes & Road Damage",
        department="Public Works Department",
        confident=True,
    )
    assert "✅ <b>Photo understood</b>  ●○○○" in photo_ok
    assert "Category: <b>Potholes &amp; Road Damage</b>" in photo_ok
    assert "Handled by: Public Works Department" in photo_ok
    assert "not fully sure" not in photo_ok
    assert "%" not in photo_ok

    text_uncertain = bot_messages.format_text_understood(
        "Streetlight",
        department="Electrical Department",
        confident=False,
    )
    assert "✅ <b>Message understood</b>  ●○○○" in text_uncertain
    assert "Category: <b>Streetlight</b>" in text_uncertain
    assert "Handled by: Electrical Department" in text_uncertain
    assert "not fully sure, so an official will double-check it for you." in text_uncertain
    assert "%" not in text_uncertain

    compat = bot_messages.format_detected("Solid Waste & Garbage", confident=True)
    assert "✅ <b>Photo understood</b>  ●○○○" in compat
    assert "Handled by: Sanitation" in compat


def test_format_target_and_eta() -> None:
    assert bot_messages.format_target(1) == "within 1 hour"
    assert bot_messages.format_target(4) == "within 4 hours"
    assert bot_messages.format_target(24) == "within 1 day"
    assert bot_messages.format_target(48) == "within 2 days"
    assert bot_messages.format_target(72) == "within 3 days"
    assert bot_messages.format_target(168) == "within 7 days"
    assert bot_messages.format_eta(4) == "within 4 hours"


def test_format_summary_and_special_char_escaping() -> None:
    dt = datetime(2026, 11, 10, 6, 30, tzinfo=UTC)

    s1 = bot_messages.format_summary(
        category="Potholes & Road Damage",
        location_text="Kegaon, Solapur North, Solapur",
        when=dt,
        description=None,
        has_photo=False,
        sla_hours=48,
    )
    assert "🧾 <b>Review your report</b>  ●●●●" in s1
    assert "🗂 Category: <b>Potholes &amp; Road Damage</b>" in s1
    assert "📍 Location: Kegaon, Solapur North, Solapur" in s1
    assert "📷 Photo: None" in s1
    assert "💬 Note: None" in s1
    assert bot_messages.format_ist(dt) in s1
    assert "⏳ Target: within 2 days" in s1

    special_note = "Broken pole <main> & gate_2 > east"
    s2 = bot_messages.format_summary(
        category="Solid Waste & Garbage",
        location_text="Old <Pune> & Naka_1",
        when=dt,
        description=special_note,
        has_photo=True,
        sla_hours=24,
    )
    assert "🗂 Category: <b>Solid Waste &amp; Garbage</b>" in s2
    assert "📍 Location: Old &lt;Pune&gt; &amp; Naka_1" in s2
    assert "📷 Photo: Attached" in s2
    assert "💬 Note: Broken pole &lt;main&gt; &amp; gate_2 &gt; east" in s2
    assert "<main>" not in s2
    assert "<Pune>" not in s2
    assert "⏳ Target: within 1 day" in s2


def test_format_submitted() -> None:
    code = "GRV-2026-AB12"
    submitted = bot_messages.format_submitted(
        code,
        department="Electrical Department",
        sla_hours=4,
    )
    assert "🎉 <b>Report submitted</b>" in submitted
    assert f"🎫 Tracking ID: <b>{code}</b>" in submitted
    assert "🏢 Department: Electrical Department" in submitted
    assert "⏳ Target: within 4 hours" in submitted
    assert "📌 Status: Submitted" in submitted


def test_format_completion() -> None:
    code = "GRV-2026-AB12"
    category = "Streetlight"
    note = "Replaced bulb on pole 14"
    completion = bot_messages.format_completion(code, category, note)
    assert "Good news! Your complaint has been resolved." in completion
    assert f"Code: {code}" in completion
    assert f"Category: {category}" in completion
    assert f"Note from the field team: {note}" in completion
    assert "<b>" not in completion


def test_format_status() -> None:
    completed_complaint = SimpleNamespace(
        tracking_code="GRV-2026-0001",
        category="Streetlight",
        status="Completed",
        created_at=datetime(2026, 11, 10, 6, 0, tzinfo=UTC),
        sla_deadline=datetime(2026, 11, 12, 6, 0, tzinfo=UTC),
        resolved_at=datetime(2026, 11, 11, 8, 30, tzinfo=UTC),
    )
    text_completed = bot_messages.format_status(completed_complaint)
    assert "🟢 <b>Current status: Completed</b>" in text_completed
    assert "Submitted" not in text_completed
    assert "In Progress" not in text_completed
    assert "▲" not in text_completed
    assert "→" not in text_completed
    assert "Reported:" in text_completed
    assert "Target:" in text_completed
    assert "Resolved:" in text_completed

    in_progress_complaint = SimpleNamespace(
        tracking_code="GRV-2026-0002",
        category="Potholes & Road Damage",
        status="In-Progress",
        created_at=datetime(2026, 11, 10, 6, 0, tzinfo=UTC),
        sla_deadline=datetime(2026, 11, 12, 6, 0, tzinfo=UTC),
        resolved_at=None,
    )
    text_in_progress = bot_messages.format_status(in_progress_complaint)
    assert "🔵 <b>Current status: In Progress</b>" in text_in_progress
    assert "Submitted" not in text_in_progress
    assert "Completed" not in text_in_progress
    assert "Potholes &amp; Road Damage" in text_in_progress
    assert "▲" not in text_in_progress
    assert "→" not in text_in_progress
    assert "Resolved:" not in text_in_progress

    submitted_complaint = SimpleNamespace(
        tracking_code="GRV-2026-0003",
        category="Solid Waste & Garbage",
        status="Submitted",
        created_at=datetime(2026, 11, 10, 6, 0, tzinfo=UTC),
        sla_deadline=datetime(2026, 11, 12, 6, 0, tzinfo=UTC),
        resolved_at=None,
    )
    text_submitted = bot_messages.format_status(submitted_complaint)
    assert "🟡 <b>Current status: Submitted</b>" in text_submitted
    assert "In Progress" not in text_submitted
    assert "Completed" not in text_submitted
    assert "▲" not in text_submitted
    assert "→" not in text_submitted
    assert "Resolved:" not in text_submitted
    assert "Reported: 10 Nov 2026" in text_submitted.splitlines()
    assert "Target: 12 Nov 2026" in text_submitted.splitlines()
    assert (
        bot_messages.format_ist(datetime(2026, 11, 10, 20, 0, tzinfo=UTC), date_only=True)
        == "11 Nov 2026"
    )
    for text in (text_completed, text_in_progress, text_submitted):
        assert text.index("Current status:") < text.index("Category:")
        assert sum(text.count(dot) for dot in ("🟡", "🔵", "🟢")) == 1
        assert not any(icon in text for icon in ("🔎", "🗂", "📌", "🕒", "⏳", "✅"))


def test_format_my_complaints() -> None:
    empty_text = bot_messages.format_my_complaints([])
    assert "not submitted any reports yet" in empty_text
    assert "Raise a Complaint" in empty_text

    complaints = [
        SimpleNamespace(
            tracking_code="GRV-2026-0001",
            category="Potholes & Road Damage",
            status="In-Progress",
        ),
        SimpleNamespace(
            tracking_code="GRV-2026-0002",
            category="Solid Waste & Garbage",
            status="Submitted",
        ),
    ]
    text = bot_messages.format_my_complaints(complaints)
    assert "📋 <b>Your reports (2)</b>" in text
    assert "🔵 <b>GRV-2026-0001</b> — Potholes &amp; Road Damage" in text
    assert "🟡 <b>GRV-2026-0002</b> — Solid Waste &amp; Garbage" in text


def test_keyboards_callback_data_and_structure() -> None:
    inline_keyboards = [
        bot_messages.welcome_keyboard(),
        bot_messages.cancel_keyboard(),
        bot_messages.photo_understood_keyboard(),
        bot_messages.retry_photo_keyboard(),
        bot_messages.text_understood_keyboard(),
        bot_messages.out_of_scope_keyboard(),
        bot_messages.evidence_keyboard(),
        bot_messages.summary_keyboard(),
        bot_messages.receipt_keyboard("GRV-2026-AB12"),
    ]
    for kb in inline_keyboards:
        for row in kb["inline_keyboard"]:
            for button in row:
                cb_data = button["callback_data"]
                assert len(cb_data.encode("utf-8")) <= 64

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.welcome_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("Raise a Complaint", "menu:new"),
        ("📋 My Reports", "menu:mine"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.cancel_keyboard()["inline_keyboard"]
        for b in row
    ] == [("✖ Cancel", "flow:cancel")]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.photo_understood_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("✅ Yes, that's right", "flow:confirm"),
        ("That's not right", "edit:category"),
        ("🔁 Send another photo", "flow:retry_photo"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.retry_photo_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("🔁 Try again", "flow:retry_photo"),
        ("✖ Cancel", "flow:cancel"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.text_understood_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("✅ Yes, that's right", "flow:confirm"),
        ("That's not right", "edit:category"),
        ("✍️ Rewrite message", "flow:rewrite"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.out_of_scope_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("✍️ Describe again", "flow:retry_text"),
        ("✖ Cancel", "flow:cancel"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.evidence_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("📷 Add photo", "evi:add"),
        ("Skip ➜", "evi:skip"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.summary_keyboard()["inline_keyboard"]
        for b in row
    ] == [
        ("✅ Submit", "sub:yes"),
        ("✖ Cancel", "sub:no"),
        ("Change location", "edit:location"),
        ("Edit description", "edit:description"),
        ("Replace photo", "edit:photo"),
        ("Change category", "edit:category"),
    ]

    assert [
        (b["text"], b["callback_data"])
        for row in bot_messages.receipt_keyboard("GRV-2026-AB12")["inline_keyboard"]
        for b in row
    ] == [
        ("🔎 Track this report", "trk:GRV-2026-AB12"),
        ("Raise a Complaint", "menu:new"),
    ]

    loc_kb = bot_messages.location_reply_keyboard()
    assert loc_kb["keyboard"][0][0] == {"text": "📍 Share location", "request_location": True}
    assert loc_kb["keyboard"][1][0] == {"text": "✖ Cancel"}


def test_telegram_client_get_me() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/bot123456:TESTTOKEN/getMe"
        assert request.method == "POST"
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": {"id": 123456, "is_bot": True, "first_name": "TestBot"},
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        client = TelegramClient(token="123456:TESTTOKEN", client=http_client)
        me = client.get_me()
        assert me == {"id": 123456, "is_bot": True, "first_name": "TestBot"}


def test_telegram_client_delete_webhook() -> None:
    recorded_body: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/bot123456:TESTTOKEN/deleteWebhook"
        assert request.method == "POST"
        recorded_body.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": True})

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        client = TelegramClient(token="123456:TESTTOKEN", client=http_client)
        client.delete_webhook()
        assert len(recorded_body) == 1
        assert recorded_body[0] == {"drop_pending_updates": False}
