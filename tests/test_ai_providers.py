"""Runs the real client libraries against a local stand-in server. No key or cost."""

import json
import re
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import BaseModel

from race_tracker import ai_providers, config
from race_tracker.ai_providers import PROVIDERS, AIError, active_provider, ask

NAMES = [provider.name for provider in PROVIDERS]


class Reply(BaseModel):
    text: str


def claude_body(text, stop_reason="end_turn"):
    return {
        "id": "m", "type": "message", "role": "assistant", "model": "m",
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
        "content": [{"type": "text", "text": text}],
    }


def openai_body(text, kind="output_text"):
    field = "refusal" if kind == "refusal" else "text"
    return {
        "id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "m",
        "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
        "output": [{
            "type": "message", "id": "m", "role": "assistant", "status": "completed",
            "content": [{"type": kind, field: text, "annotations": []}],
        }],
    }


@pytest.fixture(autouse=True)
def clean_settings(tmp_path, monkeypatch):
    """Keep the developer's own .env and keys out of every test."""
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    for provider in PROVIDERS:
        monkeypatch.delenv(provider.key_name, raising=False)
        monkeypatch.delenv(provider.model_setting, raising=False)


@pytest.fixture
def write_env():
    return lambda text: config.ENV_PATH.write_text(text)


@pytest.fixture
def server(monkeypatch):
    """A local API. Set .status and .body, then read .requests."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            api.requests.append((self.path, dict(self.headers.items()), body))
            data = json.dumps(api.body).encode()
            self.send_response(api.status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.send_header("x-should-retry", "false")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    api = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    api.status, api.body, api.requests = 200, {}, []
    threading.Thread(target=api.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{api.server_port}"
    monkeypatch.setattr(
        ai_providers, "PROVIDERS", [replace(provider, base_url=url) for provider in PROVIDERS]
    )
    yield api
    api.shutdown()
    api.server_close()


def use(name, write_env):
    provider = next(provider for provider in PROVIDERS if provider.name == name)
    write_env(f"{provider.key_name}=secret-key\n")
    return provider


# --- Choosing a provider -----------------------------------------------------


def test_no_key():
    assert active_provider() is None
    with pytest.raises(AIError, match="Add an API key"):
        ask("i", "d", Reply)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("ANTHROPIC_API_KEY=a\n", "Claude"),
        ("OPENAI_API_KEY=a\n", "OpenAI"),
        ("XAI_API_KEY=a\n", "Grok"),
        ("XAI_API_KEY=a\nOPENAI_API_KEY=b\nANTHROPIC_API_KEY=c\n", "Grok"),
        ("OPENAI_API_KEY=b\nANTHROPIC_API_KEY=c\n", "OpenAI"),
        ("ANTHROPIC_API_KEY=\nOPENAI_API_KEY=' '\nXAI_API_KEY=a\n", "Grok"),
        ("# OPENAI_API_KEY=a\nANTHROPIC_API_KEY=c\n", "Claude"),
    ],
)
def test_first_filled_key_in_dotenv_wins(write_env, content, expected):
    write_env(content)
    assert active_provider().name == expected


def test_dotenv_comes_before_the_terminal(write_env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-terminal")
    assert active_provider().name == "Claude"
    write_env("XAI_API_KEY=from-file\n")
    assert active_provider().name == "Grok"


def test_model_can_be_changed(write_env):
    write_env("XAI_API_KEY=a\n")
    assert active_provider().model == "grok-4.7"
    write_env("XAI_API_KEY=a\nGROK_MODEL=other\nOPENAI_MODEL=unused\n")
    assert active_provider().model == "other"


def test_template_works_as_shipped(write_env):
    template = (config.PROJECT_DIR / ".env.example").read_text()
    write_env(template)
    assert active_provider() is None
    for provider in PROVIDERS:
        write_env(template.replace(f"{provider.key_name}=", f"{provider.key_name}=a"))
        assert active_provider() == provider and provider.model == provider.default_model
        assert re.search(rf"# +{re.escape(provider.default_model)} .*\(DEFAULT\)", template)


def test_grok_key_goes_only_to_xai():
    addresses = {provider.name: provider.base_url for provider in PROVIDERS}
    assert addresses == {"Claude": None, "OpenAI": None, "Grok": "https://api.x.ai/v1"}


# --- Requests ----------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_request_and_answer(server, write_env, name):
    provider = use(name, write_env)
    make_body = claude_body if name == "Claude" else openai_body
    server.body = make_body('{"text": "hello"}')
    assert ask("instructions", "data", Reply) == Reply(text="hello")
    [(path, headers, body)] = server.requests
    assert "secret-key" in " ".join(headers.values())
    assert body["model"] == provider.default_model
    if name == "Claude":
        assert path.endswith("/messages") and body["system"] == "instructions"
        assert body["output_config"]["effort"] == "medium"
        assert body["max_tokens"] == ai_providers.MAX_OUTPUT_TOKENS
    else:
        assert path.endswith("/responses") and body["instructions"] == "instructions"
        assert body["store"] is False
        assert body["max_output_tokens"] == ai_providers.MAX_OUTPUT_TOKENS


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize(
    ("status", "detail", "message"),
    [
        (401, "invalid key secret-key", "did not accept the API key. Check"),
        (400, "Incorrect API key provided: secret-key", "did not accept the API key"),
        (400, "Your credit balance is too low", "out of credit"),
        (429, "You exceeded your current quota", "out of credit"),
        (429, "slow down", "too many requests"),
        (404, "no such model", "cannot use the model"),
        (400, "bad schema", "could not complete"),
        (500, "oops", "could not complete"),
    ],
)
def test_errors_are_friendly_and_hide_the_key(server, write_env, name, status, detail, message):
    use(name, write_env)
    server.status = status
    server.body = {"type": "error", "error": {"type": "x", "message": detail}}
    with pytest.raises(AIError, match=message) as caught:
        ask("i", "d", Reply)
    assert name in str(caught.value) and "secret-key" not in str(caught.value)


@pytest.mark.parametrize("name", NAMES)
def test_refusals_and_broken_answers(server, write_env, name):
    use(name, write_env)
    claude = name == "Claude"
    server.body = claude_body("{}", "refusal") if claude else openai_body("no", "refusal")
    with pytest.raises(AIError, match="usable answer|incomplete"):
        ask("i", "d", Reply)
    server.body = (claude_body if claude else openai_body)('{"text": "cut o')
    with pytest.raises(AIError, match="incomplete"):
        ask("i", "d", Reply)


def test_unreachable(write_env, monkeypatch):
    use("Grok", write_env)
    offline = [replace(provider, base_url="http://127.0.0.1:9") for provider in PROVIDERS]
    monkeypatch.setattr(ai_providers, "PROVIDERS", offline)
    with pytest.raises(AIError, match="Could not reach Grok"):
        ask("i", "d", Reply)
