from unittest.mock import Mock

import pytest
from pydantic import SecretStr
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models.test import TestModel

from app.ai import agent as agent_module
from app.ai import decide as decide_module
from app.ai.agent import get_support_agent, write_reply
from app.ai.schemas import AgentReply, Classification, Issue
from app.config import settings

def classification(**changes) -> Classification:
    values = {
        "section": "paddle-boards",
        "language": "en",
        "needs_human": False,
        "reason": "ok",
        "acknowledgement": "Thanks. A colleague will reply within one business day.",
    }
    return Classification(**{**values, **changes})

def agent_reply(**changes) -> AgentReply:
    values = {
        "action": "reply",
        "reply": "Hello\n\nHarbor & Pine support",
        "reasoning": "answered",
        "enough_information": True,
        "promises_an_action": False,
    }
    return AgentReply(**{**values, **changes})

def run(monkeypatch: pytest.MonkeyPatch, classified: Classification, answer=None, **kwargs):
    monkeypatch.setattr(decide_module, "classify", Mock(return_value=classified))
    writer = Mock(return_value=answer)
    monkeypatch.setattr(decide_module, "write_reply", writer)
    return decide_module.decide("thread", **kwargs), writer


def test_attachments_escalate_without_calling_the_agent(monkeypatch) -> None:
    result, writer = run(monkeypatch, classification(), has_attachments=True)
    assert result.action == "escalate"
    writer.assert_not_called()
    
def test_needs_human_and_other_topics_escalate_without_a_draft(monkeypatch) -> None:
    result, writer =  run(monkeypatch, classification(needs_human=True, reason="refund"))
    assert (result.action, result.reason) == ("escalate", "refund")
    result, writer = run(monkeypatch, classification(section="other"))
    assert result.action == "escalate"
    writer.assert_not_called()

def test_empty_acknowledgement_falls_back_to_a_safe_message(monkeypatch) -> None:
    result, _=run(monkeypatch, classification(needs_human=True, acknowledgement=" "))
    assert "colleague" in result.reply

def test_a_normal_answer_is_sent(monkeypatch) -> None:
    result, _=run(monkeypatch, classification(), agent_reply())
    assert result.action == "reply"

def test_a_promised_action_or_missing_information_escalates(monkeypatch) -> None:
    result, _= run(monkeypatch, classification(), agent_reply(promises_an_action=True))
    assert result.action =="escalate"
    result, _= run(monkeypatch, classification(), agent_reply(enough_information=False))
    assert result.action == "escalate"

def test_fulfillment_steps_go_to_a_colleague(monkeypatch) -> None:
    issue = Issue(product="paddle-board", problem="missing-accessory", order_number="1")
    result, _= run(monkeypatch, classification(), agent_reply(issue=issue))
    assert (result.action, result.proposed_action) == ("escalate", "ship-part")

def test_valve_check_is_sent_to_the_customer(monkeypatch) -> None:
    issue = Issue(product="paddle-board", problem="slow-leak")
    result, _= run(monkeypatch, classification(), agent_reply(issue=issue))
    assert result.action == "reply"

@pytest.fixture
def support_agent(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "agentrouter_api_key", SecretStr("test-key"))
    entries = [{"section": "shipping", "title": "Orders", "content": "Amazon ships orders."}]
    monkeypatch.setattr(agent_module.db, "get_sections", Mock(return_value=entries))
    get_support_agent.cache_clear()
    yield get_support_agent()
    get_support_agent.cache_clear()

def reply_args(reply: str) -> dict:
    return {
        "action": "reply",
        "reply": reply,
        "reasoning": "r",
        "enough_information": True,
        "promises_an_action": False,
    }

def test_agent_returns_a_validated_reply(support_agent)-> None:
    with support_agent.override(model=TestModel(custom_output_args=reply_args("Hi there"))):
        assert write_reply("thread", "shipping").reply == "Hi there"

def test_agent_rejects_replies_that_mention_ai(support_agent) -> None:
    model = TestModel(custom_output_args=reply_args("I am an AI assistant"))
    with support_agent.override(model=model), pytest.raises(UnexpectedModelBehavior):
        write_reply("thread", "shipping") 
