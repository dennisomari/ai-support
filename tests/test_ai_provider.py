from unittest.mock import Mock, sentinel

import pytest
from pydantic import SecretStr
from pydantic_ai.models.openai import OpenAIChatModel

from app.ai import provider
from app.ai.agent import get_support_agent
from app.ai.classifier import get_classifier
from app.config import settings


def test_ai_agents_can_be_built_with_agentrouter_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "agentrouter_api_key", SecretStr("test-key"))
    get_classifier.cache_clear()
    get_support_agent.cache_clear()

    try:
        assert get_classifier() is not None
        assert get_support_agent() is not None
    finally:
        get_classifier.cache_clear()
        get_support_agent.cache_clear()


def test_agentrouter_model_builds_openai_chat_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agentrouter_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "agentrouter_base_url", "https://router.example/v1")

    model = provider.get_agentrouter_model("example-model")

    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == "example-model"


def test_agentrouter_model_uses_openai_chat_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agentrouter_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "agentrouter_base_url", "https://router.example/v1/")
    provider_factory = Mock(return_value=sentinel.provider)
    model_factory = Mock(return_value=sentinel.model)
    monkeypatch.setattr(provider, "OpenAIProvider", provider_factory)
    monkeypatch.setattr(provider, "OpenAIChatModel", model_factory)

    result = provider.get_agentrouter_model("example-model")

    assert result is sentinel.model
    provider_factory.assert_called_once_with(
        base_url="https://router.example/v1",
        api_key="test-key",
    )
    model_factory.assert_called_once_with("example-model", provider=sentinel.provider)


def test_agentrouter_model_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agentrouter_api_key", SecretStr(""))

    with pytest.raises(RuntimeError, match="AGENTROUTER_API_KEY"):
        provider.get_agentrouter_model("example-model")
