"""LLM access. Models run ONLY on the Azure VM; this file just talks to Ollama over HTTP.

Two roles, each with its own model name from settings (and overridable per call):
  UNDERSTANDING - turns Kiswahili/English/mixed text into a structured English intent
  AGENT         - plans and calls tools
"""
import json
import time
from dataclasses import dataclass, field
from enum import Enum

import httpx
from django.conf import settings


class Role(str, Enum):
    UNDERSTANDING = "UNDERSTANDING"
    AGENT = "AGENT"


class AIServerUnavailable(Exception):
    """The VM is stopped, Tailscale is down, or Ollama did not answer in time."""


@dataclass
class ChatResult:
    content: str
    tool_calls: list = field(default_factory=list)  # [{"name": str, "arguments": dict}]
    seconds: float = 0.0


def model_for(role: Role) -> str:
    return settings.UNDERSTANDING_MODEL if role == Role.UNDERSTANDING else settings.AGENT_MODEL


class OllamaProvider:
    def __init__(self, base_url=None, timeout=600, retries=2, transport=None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.retries = retries
        # A slow answer may take minutes on the CPU VM, but a VM that is off should be reported within seconds.
        self._client = httpx.Client(timeout=httpx.Timeout(timeout, connect=5), transport=transport)

    def _post(self, path, payload):
        last = None
        for attempt in range(self.retries + 1):
            try:
                r = self._client.post(f"{self.base_url}{path}", json=payload)
                r.raise_for_status()
                return r.json()
            except (httpx.ConnectError, httpx.TimeoutException) as exc:
                last = exc
                time.sleep(0.5 * (attempt + 1))
            except httpx.HTTPStatusError as exc:  # model missing, bad request: retrying will not help
                raise RuntimeError(f"AI server error {exc.response.status_code}: {exc.response.text[:200]}") from exc
        raise AIServerUnavailable("AI server not reachable (is the VM running and Tailscale connected?)") from last

    def list_models(self):
        try:
            r = self._client.get(f"{self.base_url}/api/tags", timeout=8)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise AIServerUnavailable("AI server not reachable (is the VM running and Tailscale connected?)") from exc
        return [m["name"] for m in r.json().get("models", [])]

    def chat(self, messages, role=Role.AGENT, model=None, tools=None, json_schema=None, temperature=0.1, think=False):
        """One chat turn. json_schema forces valid JSON output; tools enables tool calling."""
        payload = {"model": model or model_for(role), "messages": messages, "stream": False,
                   "think": think,  # Qwen3.5 "thinks" by default, which is slow on CPU
                   "options": {"temperature": temperature}}
        if tools:
            payload["tools"] = tools
        if json_schema:
            payload["format"] = json_schema
        started = time.perf_counter()
        data = self._post("/api/chat", payload)
        msg = data.get("message", {})
        calls = [{"name": c["function"]["name"], "arguments": c["function"].get("arguments", {})}
                 for c in msg.get("tool_calls", [])]
        return ChatResult(msg.get("content", ""), calls, time.perf_counter() - started)

    def chat_json(self, messages, schema, role=Role.UNDERSTANDING, model=None):
        """Chat expecting JSON; retries once if the model returns invalid JSON."""
        for _ in range(2):
            result = self.chat(messages, role=role, model=model, json_schema=schema)
            try:
                return json.loads(result.content), result.seconds
            except json.JSONDecodeError:
                continue
        raise ValueError("Model returned invalid JSON twice.")

    def stream(self, messages, role=Role.AGENT, model=None):
        """Yield text chunks as they are generated."""
        payload = {"model": model or model_for(role), "messages": messages, "stream": True}
        try:
            with self._client.stream("POST", f"{self.base_url}/api/chat", json=payload) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        yield chunk.get("message", {}).get("content", "")
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise AIServerUnavailable("AI server not reachable (is the VM running and Tailscale connected?)") from exc
