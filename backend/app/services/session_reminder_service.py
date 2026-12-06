"""Send one reminder per inactivity period without extending the draft lifetime."""

import json
import logging
import secrets

from app.services import bot_messages, session_service
from app.services.telegram_api import TelegramClient, inline_keyboard

logger = logging.getLogger(__name__)

# Compare-and-set prevents a scan from overwriting a renewed or deleted draft.
_REPLACE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
    return 1
end
return 0
"""


def send_due_reminders(client: TelegramClient) -> None:
    r = session_service.get_redis()
    for key in r.scan_iter(match="tg:session:*", count=100):
        try:
            raw = r.get(key)
            if raw is None or not 0 < r.ttl(key) <= 120:
                continue
            session = json.loads(raw)
            if not isinstance(session, dict) or session.get("expiry_reminder_token"):
                continue
            if session.get("state") not in {state.value for state in session_service.State}:
                continue
            token = secrets.token_hex(8)
            session["expiry_reminder_token"] = token
            claimed = json.dumps(session)
            if not r.eval(_REPLACE, 1, key, raw, claimed):
                continue
            try:
                client.send_message(
                    int(key.rsplit(":", 1)[1]),
                    bot_messages.MSG_EXPIRING,
                    parse_mode=bot_messages.PARSE_MODE,
                    reply_markup=inline_keyboard([[
                        ("Continue complaint", f"expiry:continue:{token}"),
                        ("Discard complaint", f"expiry:discard:{token}"),
                    ]]),
                )
            except Exception:
                # Allow a later poll to retry, but never restore a changed/expired draft.
                r.eval(_REPLACE, 1, key, claimed, raw)
                raise
        except Exception as exc:
            logger.warning("Session reminder failed (%s)", type(exc).__name__)
