import json
from unittest.mock import Mock

import pytest

from app.services import bot_messages, session_reminder_service, session_service
from tests.test_session_service import FakeRedis


class ReminderRedis(FakeRedis):
    def scan_iter(self, **kwargs):
        return list(self._data)

    def eval(self, script, count, key, expected, replacement):
        if self.get(key) != expected:
            return 0
        self._data[key] = replacement
        return 1


@pytest.fixture
def redis(monkeypatch):
    r = ReminderRedis()
    monkeypatch.setattr(session_service, "get_redis", lambda: r)
    session_service.save_session(123, session_service.new_session())
    return r


@pytest.mark.parametrize("ttl,expected", [(121, 0), (120, 1), (1, 1), (0, 0), (-2, 0)])
def test_reminder_window_and_no_duplicates(redis, ttl, expected):
    key = session_service.session_key(123)
    redis._ttls[key] = ttl
    client = Mock()
    session_reminder_service.send_due_reminders(client)
    session_reminder_service.send_due_reminders(client)
    assert client.send_message.call_count == expected
    assert redis.ttl(key) == ttl
    if expected:
        assert client.send_message.call_args.args == (123, bot_messages.MSG_EXPIRING)


def test_activity_rearms_reminder(redis):
    key = session_service.session_key(123)
    redis._ttls[key] = 120
    client = Mock()
    session_reminder_service.send_due_reminders(client)
    old_token = session_service.load_session(123)["expiry_reminder_token"]
    session_service.save_session(123, session_service.load_session(123))
    assert "expiry_reminder_token" not in session_service.load_session(123)
    session_reminder_service.send_due_reminders(client)
    assert client.send_message.call_count == 1
    redis._ttls[key] = 120
    session_reminder_service.send_due_reminders(client)
    assert client.send_message.call_count == 2
    assert session_service.load_session(123)["expiry_reminder_token"] != old_token


def test_failed_send_can_retry_without_extending_session(redis):
    key = session_service.session_key(123)
    redis._ttls[key] = 120
    client = Mock()
    client.send_message.side_effect = RuntimeError("offline")
    session_reminder_service.send_due_reminders(client)
    assert "expiry_reminder_token" not in json.loads(redis.get(key))
    assert redis.ttl(key) == 120
    client.send_message.side_effect = None
    session_reminder_service.send_due_reminders(client)
    assert client.send_message.call_count == 2


def test_deleted_session_is_not_recreated(redis):
    session_service.delete_session(123)
    client = Mock()
    session_reminder_service.send_due_reminders(client)
    client.send_message.assert_not_called()
