from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langfuse import Langfuse
from openai import APIConnectionError, APITimeoutError
from pydantic import BaseModel, ValidationError

from core.config import settings


logger = logging.getLogger(__name__)
PROVIDER_ATTEMPT_TIMEOUT_SECONDS = 120


class LLMProviderError(RuntimeError):
    """A configured language model provider could not complete a request."""


class NoLLMProvidersConfigured(LLMProviderError):
    """No provider has both an API key and a model configured."""


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    api_key: str = field(repr=False)
    base_url: str | None = None


def configured_providers() -> list[Provider]:
    available = {
        "groq": (settings.groq_api_key, settings.groq_model, "https://api.groq.com/openai/v1"),
        "openrouter": (settings.openrouter_api_key, settings.openrouter_model, "https://openrouter.ai/api/v1"),
    }

    providers: list[Provider] = []
    for name in settings.llm_provider_order.split(","):
        provider_name = name.strip().lower()
        if not provider_name:
            continue
        if provider_name not in available:
            logger.warning("Ignoring unknown LLM provider name: %s", provider_name)
            continue

        api_key, model, base_url = available[provider_name]
        if api_key is None:
            continue
        key_value = api_key.get_secret_value().strip()
        if key_value:
            providers.append(
                Provider(
                    name=provider_name,
                    model=model,
                    api_key=key_value,
                    base_url=base_url,
                )
            )
    return providers


@lru_cache(maxsize=1)
def get_langfuse_client() -> Langfuse | None:
    public_key = settings.langfuse_public_key
    secret_key = settings.langfuse_secret_key
    if public_key is None or secret_key is None:
        return None
    public_value = public_key.get_secret_value().strip()
    secret_value = secret_key.get_secret_value().strip()
    if not public_value or not secret_value:
        return None
    return Langfuse(
        public_key=public_value,
        secret_key=secret_value,
        base_url=settings.langfuse_base_url,
        tracing_enabled=True,
    )


def _response_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "".join(text_parts)
    raise ValueError("The model response was not text.")


def _validated_output(response: Any, output_model: type[BaseModel]) -> dict[str, Any]:
    if isinstance(response, output_model):
        return response.model_dump(mode="json")
    if isinstance(response, BaseModel):
        return output_model.model_validate(response.model_dump()).model_dump(mode="json")
    if isinstance(response, dict):
        return output_model.model_validate(response).model_dump(mode="json")
    result = json.loads(_response_text(response))
    if not isinstance(result, dict):
        raise ValueError("The model response was not a JSON object.")
    return output_model.model_validate(result).model_dump(mode="json")


def _validation_error_label(exc: ValidationError) -> str:
    """Describe schema failures without logging customer text or returned values."""
    issues = []
    for error in exc.errors(include_input=False):
        location = ".".join(str(part) for part in error.get("loc", ())) or "response"
        issues.append(f"{location}:{error.get('type', 'invalid')}")
    return "schema validation (" + ", ".join(issues[:8]) + ")"


async def _call_provider(
    provider: Provider,
    *,
    agent_name: str,
    system_prompt: str,
    user_prompt: str,
    attempt: int,
    output_model: type[BaseModel],
) -> dict[str, Any]:
    model = ChatOpenAI(
        model=provider.model,
        api_key=provider.api_key,
        base_url=provider.base_url,
        temperature=0,
        # Individual providers get time to respond; the complete graph below
        # has its own two-minute deadline across all specialist calls.
        timeout=45,
        max_retries=0,
    )
    # Constrained JSON Schema output keeps every specialist aligned with the
    # Pydantic contract instead of relying on prompt-only JSON mode.
    structured_model = model.with_structured_output(
        output_model,
        method="json_schema",
        strict=True,
    )
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]

    async def invoke_with_deadline():
        # The HTTP client's timeout is an idle/read timeout, not a guaranteed
        # wall-clock limit. This enforces a real maximum for the full response.
        async with asyncio.timeout(PROVIDER_ATTEMPT_TIMEOUT_SECONDS):
            return await structured_model.ainvoke(messages)

    langfuse = get_langfuse_client()
    if langfuse is None:
        response = await invoke_with_deadline()
        return _validated_output(response, output_model)

    with langfuse.start_as_current_observation(
        name=f"agent.{agent_name}",
        as_type="generation",
        model=provider.model,
        input=None,
        output=None,
        metadata={"agent": agent_name, "provider": provider.name, "attempt": attempt},
    ) as observation:
        try:
            response = await invoke_with_deadline()
            result = _validated_output(response, output_model)
        except Exception as exc:
            observation.update(
                level="ERROR",
                status_message=(
                    _validation_error_label(exc)
                    if isinstance(exc, ValidationError)
                    else type(exc).__name__
                ),
                output={"outcome": "failed"},
            )
            raise
        observation.update(output={"outcome": "success"})
        return result


def _can_fallback(exc: Exception) -> bool:
    if isinstance(
        exc,
        (
            APIConnectionError,
            APITimeoutError,
            TimeoutError,
            json.JSONDecodeError,
            ValidationError,
            ValueError,
        ),
    ):
        return True
    return getattr(exc, "status_code", None) in {
        400, 401, 402, 403, 408, 409, 429, 500, 502, 503, 504
    }


def _safe_error_label(exc: Exception) -> str:
    status_code = getattr(exc, "status_code", None)
    if isinstance(exc, ValidationError):
        return _validation_error_label(exc)
    return f"HTTP {status_code}" if status_code else type(exc).__name__


async def invoke_json(
    *,
    agent_name: str,
    system_prompt: str,
    user_prompt: str,
    output_model: type[BaseModel],
) -> tuple[dict[str, Any], str, str]:
    providers = configured_providers()
    if not providers:
        raise NoLLMProvidersConfigured(
            "No LLM provider is configured. Add at least one provider API key to backend/.env."
        )

    failures: list[str] = []
    for attempt, provider in enumerate(providers, start=1):
        started_at = time.monotonic()
        try:
            result = await _call_provider(
                provider,
                agent_name=agent_name,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                attempt=attempt,
                output_model=output_model,
            )
            logger.info(
                "LLM provider %s completed agent %s in %.2fs",
                provider.name,
                agent_name,
                time.monotonic() - started_at,
            )
            return result, provider.name, provider.model
        except Exception as exc:
            error_label = _safe_error_label(exc)
            logger.warning(
                "LLM provider %s failed for agent %s after %.2fs (%s)",
                provider.name,
                agent_name,
                time.monotonic() - started_at,
                error_label,
            )
            failures.append(f"{provider.name}: {error_label}")
            if not _can_fallback(exc):
                raise LLMProviderError(
                    f"Provider {provider.name} rejected the request ({error_label})."
                ) from exc

    attempted = ", ".join(failures)
    raise LLMProviderError(f"All configured LLM providers failed. Attempts: {attempted}")
