from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

from src.alerts.slack import send_slack_alert
from src.models.schemas import AlertEvent

WEBHOOK_URL = "https://example.invalid/slack-webhook"


def make_event() -> AlertEvent:
    return AlertEvent(
        channel="slack",
        title="Cost spike detected for aws/EC2",
        body="*Cloud:* aws\n*Service:* EC2",
        dedupe_key="aws:demo:EC2:2026-01-01",
        records=[],
        created_at=datetime.now(timezone.utc),
    )


class SlackAlertTests(unittest.TestCase):
    def test_returns_false_without_webhook(self) -> None:
        fake_requests = mock.MagicMock()
        with mock.patch.dict(sys.modules, {"requests": fake_requests}):
            self.assertFalse(send_slack_alert("", make_event()))
        fake_requests.post.assert_not_called()

    def test_posts_block_kit_payload(self) -> None:
        event = make_event()
        fake_requests = mock.MagicMock()
        fake_requests.post.return_value.ok = True
        with mock.patch.dict(sys.modules, {"requests": fake_requests}):
            self.assertTrue(send_slack_alert(WEBHOOK_URL, event))

        fake_requests.post.assert_called_once_with(
            WEBHOOK_URL,
            json={
                "text": event.title,
                "blocks": [
                    {"type": "header", "text": {"type": "plain_text", "text": event.title}},
                    {"type": "section", "text": {"type": "mrkdwn", "text": event.body}},
                ],
            },
            timeout=10,
        )

    def test_returns_false_when_webhook_rejects_payload(self) -> None:
        fake_requests = mock.MagicMock()
        fake_requests.post.return_value.ok = False
        with mock.patch.dict(sys.modules, {"requests": fake_requests}):
            self.assertFalse(send_slack_alert(WEBHOOK_URL, make_event()))

    def test_raises_when_requests_is_missing(self) -> None:
        with mock.patch.dict(sys.modules, {"requests": None}):
            with self.assertRaises(RuntimeError):
                send_slack_alert(WEBHOOK_URL, make_event())


if __name__ == "__main__":
    unittest.main()
