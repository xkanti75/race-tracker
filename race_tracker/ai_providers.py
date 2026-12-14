"""Claude, OpenAI and Grok behind one function, chosen by the API key in .env."""

import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

import anthropic
import openai
from dotenv import dotenv_values
from pydantic import BaseModel, ValidationError

from race_tracker import config

MAX_OUTPUT_TOKENS = 8000  # caps the cost, and includes the model's reasoning
_CLIENT_OPTIONS = {"timeout": 120, "max_retries": 1}

Answer = TypeVar("Answer", bound=BaseModel)


class AIError(Exception):
    """An AI request failed. The message is safe to show to the user."""


@dataclass(frozen=True)
class Provider:
    name: str
    key_name: str
    model_setting: str
    default_model: str
    send: Callable[..., BaseModel | None]
    base_url: str | None = None  # None means the library's own default

    @property
    def model(self) -> str:
        return config.setting(self.model_setting, self.default_model)


def _send_claude(
    provider: Provider, key: str, instructions: str, data: str, answer_type: type[Answer]
) -> Answer | None:
    with anthropic.Anthropic(
        api_key=key, base_url=provider.base_url, **_CLIENT_OPTIONS
    ) as client:
        response = client.messages.parse(
            model=provider.model,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=instructions,
            messages=[{"role": "user", "content": data}],
            output_config={"effort": "medium"},  # Sonnet's own default is high
            output_format=answer_type,
        )
    return None if response.stop_reason == "refusal" else response.parsed_output


def _send_openai(
    provider: Provider, key: str, instructions: str, data: str, answer_type: type[Answer]
) -> Answer | None:
    """Also used for Grok, because xAI's API works with the OpenAI library."""
    with openai.OpenAI(api_key=key, base_url=provider.base_url, **_CLIENT_OPTIONS) as client:
        response = client.responses.parse(
            model=provider.model,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            instructions=instructions,
            input=data,
            text_format=answer_type,
            store=False,
        )
    return response.output_parsed


PROVIDERS = [
    Provider("Claude", "ANTHROPIC_API_KEY", "CLAUDE_MODEL", "claude-sonnet-5-5", _send_claude),
    Provider("OpenAI", "OPENAI_API_KEY", "OPENAI_MODEL", "gpt-6.1-terra", _send_openai),
    Provider(
        "Grok", "XAI_API_KEY", "GROK_MODEL", "grok-4.7", _send_openai,
        base_url="https://api.x.ai/v1",
    ),
]


def _active() -> tuple[Provider, str] | None:
    """The provider to use and its key.

    The first filled-in key in .env wins, in the order the file lists them. Keys set in
    the terminal are used only when .env has none. .env is read each time, so a new key
    works without restarting the app.
    """
    providers = {provider.key_name: provider for provider in PROVIDERS}
    for name, value in dotenv_values(config.ENV_PATH).items():
        if name in providers and value and value.strip():
            return providers[name], value.strip()
    for provider in PROVIDERS:
        if value := os.environ.get(provider.key_name, "").strip():
            return provider, value
    return None


def active_provider() -> Provider | None:
    found = _active()
    return found[0] if found else None


def _explain(error: Exception, provider: Provider) -> str:
    """Turn an API error into advice. The original text is left out: it can include the key."""
    status, text = getattr(error, "status_code", None), str(error).lower()
    if isinstance(error, anthropic.APIConnectionError | openai.APIConnectionError):
        return f"Could not reach {provider.name}. Check your connection and try again."
    if status == 401 or (status == 400 and "api key" in text):
        return f"{provider.name} did not accept the API key. Check {provider.key_name} in .env."
    if status in (400, 402, 403, 429) and ("credit" in text or "quota" in text):
        return f"Your {provider.name} API account may be out of credit. Check its billing page."
    if status == 429:
        return f"{provider.name} is getting too many requests. Try again in a minute."
    if status in (403, 404):
        return (
            f"Your {provider.name} key cannot use the model {provider.model}. "
            f"Set {provider.model_setting} to a different one."
        )
    return f"{provider.name} could not complete the request. Try again in a minute."


def ask(instructions: str, data: str, answer_type: type[Answer]) -> Answer:
    """Send one request to the active provider and return its validated answer."""
    found = _active()
    if found is None:
        raise AIError("Add an API key to the .env file to use AI.")
    provider, key = found
    try:
        answer = provider.send(provider, key, instructions, data, answer_type)
    except (anthropic.AnthropicError, openai.OpenAIError) as error:
        raise AIError(_explain(error, provider)) from None
    except ValidationError:
        raise AIError("The AI answer was incomplete. Try again.") from None
    if answer is None:
        raise AIError("The AI did not give a usable answer. Try again.")
    return answer
