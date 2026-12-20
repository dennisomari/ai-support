import base64
from unittest.mock import Mock

import pytest

from app import pipeline
from app.ai.agent import FORBIDDEN
from app.ai.schemas import Decision
from app.gmail import get_body, strip_quoted


def make_message(message_id: str, labels: list[str] | None = None, **headers: str) -> dict:
    values = {"from": "Customer <c@example.com>", "message-id": f"<{message_id}>", **headers}
    return {
        "id": message_id,
        "threadId": "t1",
        "labelIds": labels or [],
        "snippet": "Hello",
        "payload": {"headers": [{"name": k, "value": v} for k, v in values.items()]},
    }

def make_mail(*messages: dict) -> Mock:
    gmail = Mock()
    gmail.address = "help@example.com"
    gmail.get_message.return_value = messages[0]
    gmail.get_thread.return_value = {"messages": list(messages)}
    gmail.is_escalated.return_value = False
    gmail.send_reply.return_value = {"id": "out"}
    return gmail

@pytest.fixture
def fake_db(monkeypatch: pytest.MonkeyPatch) -> Mock:
    database = Mock()
    database.upsert_ticket.return_value = 1
    monkeypatch.setattr(pipeline, "db", database)
    return database

def  test_a_reply_is_never_sent_twice(fake_db: Mock) -> None:
    ours = make_message("out", ["SENT"], **{"from": "help@example.com", "in-reply-to": "<m1>"})
    gmail = make_mail(make_message("m1"), ours)
    status, _ = pipeline.process(gmail, "m1")
    assert status == "processed"
    gmail.send_reply.assert_not_called()

def test_only_the_newest_customer_message_is_answered(fake_db: Mock) -> None:
    gmail = make_mail(make_message("m1"), make_message("m2"))
    status, _ = pipeline.process(gmail, "m1")
    assert status == "skipped"
    gmail.send_reply.assert_not_called()

def test_escalation_is_recorded_even_if_sending_fails(fake_db: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    decision = Decision(action="escalate", section="shipping", reply="Thanks", reason="status")
    monkeypatch.setattr(pipeline, "decide", Mock(return_value=decision))
    gmail = make_mail(make_message("m1"))
    gmail.send_reply.side_effect = RuntimeError("send failed")
    with pytest.raises(RuntimeError):
        pipeline.process(gmail, "m1")
    gmail.add_label.assert_called_once_with("m1", "needs-human")

def test_html_only_email_is_read() -> None:
    data = base64.urlsafe_b64encode(b"<p>My board</p><blockquote>old</blockquote>").decode()
    message = {"payload": {"mimeType":  "text/html", "body": {"data": data}}}
    assert get_body(message) =="My board"

def test_wrapped_quote_header_is_removed() -> None:
    text = "Thanks\n\nOn Fri, 11 Dec 2026, Harbor & Pine <\nhelp@example.com> wrote:\n> old"
    assert strip_quoted(text) == "Thanks"

def test_french_replies_are_not_mistaken_for_mentioning_ai() -> None:
    assert not FORBIDDEN.search("J'ai bien recu votre message")
    assert FORBIDDEN.search("I am an AI")