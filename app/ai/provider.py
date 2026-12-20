from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.config import settings


def get_agentrouter_model(model_name: str) -> OpenAIChatModel:
    api_key = settings.agentrouter_api_key.get_secret_value()
    if not api_key:
        raise RuntimeError("Set AGENTROUTER_API_KEY in .env to use AI features.")

    provider = OpenAIProvider(
        base_url=settings.agentrouter_base_url.rstrip("/"),
        api_key=api_key,
    )
    return OpenAIChatModel(model_name, provider=provider)
