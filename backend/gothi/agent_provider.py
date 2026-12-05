"""Optional OpenAI-compatible intent classification over allowlisted signals."""

import asyncio
import json
import os
import re
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlsplit

import httpx2
from pydantic import ValidationError

from .agent_contracts import Intent, Language, ProviderMode
from .contracts import Contract


MAX_RESPONSE = 4096
MAX_SIGNALS = 5


class Classification(Contract):
    intent: Intent


class ProviderError(ValueError):
    pass


class Provider(Protocol):
    mode: ProviderMode
    model: str | None

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent | None: ...


class DeterministicProvider:
    mode: ProviderMode = "deterministic"
    model = None

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> None:
        return None


@dataclass(frozen=True)
class CompatibleProvider:
    mode: ProviderMode
    model: str
    origin: str
    key: str | None = field(repr=False, default=None)

    @classmethod
    def configured(cls, mode: ProviderMode, endpoint: str, model: str, key: str | None = None):
        parsed = urlsplit(endpoint)
        if (mode not in {"local", "external"} or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", model)
                or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in {"", "/", "/v1", "/v1/"} or len(endpoint) > 250):
            raise ValueError("Invalid Copilot provider configuration.")
        port = parsed.port
        if mode == "local" and (parsed.hostname not in {"127.0.0.1", "::1"} or parsed.scheme not in {"http", "https"}):
            raise ValueError("Local Copilot providers require a literal loopback address.")
        if mode == "external" and (parsed.scheme != "https" or port not in {None, 443}
                                   or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", parsed.hostname)
                                   or not re.search(r"\.[a-z][a-z0-9-]+$", parsed.hostname)
                                   or parsed.hostname.endswith((".local", ".localhost", ".internal"))):
            raise ValueError("External Copilot providers require a configured HTTPS DNS host.")
        return cls(mode, model, f"{parsed.scheme}://{parsed.netloc}", key)

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent | None:
        if not 2 <= len(signals) <= MAX_SIGNALS:
            return None
        return asyncio.run(self._classify(signals, language, seconds))

    async def _classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        payload = {
            "model": self.model, "temperature": 0, "max_tokens": 40,
            "messages": [
                {"role": "system", "content": "Select one of the supplied intent codes. Return JSON with one intent field."},
                {"role": "user", "content": json.dumps({"language": language, "intent_signals": signals})},
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            async with asyncio.timeout(seconds), httpx2.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=seconds,
            ) as client:
                async with client.stream("POST", self.origin + "/v1/chat/completions", json=payload, headers=headers) as res:
                    res.raise_for_status()
                    if res.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ProviderError("provider_invalid")
                    content = bytearray()
                    async for part in res.aiter_raw(chunk_size=1024):
                        content.extend(part)
                        if len(content) > MAX_RESPONSE:
                            raise ProviderError("provider_invalid")
        except (httpx2.HTTPError, TimeoutError):
            raise ProviderError("provider_unavailable") from None
        try:
            output = Classification.model_validate_json(json.loads(content)["choices"][0]["message"]["content"])
        except (ValidationError, ValueError, TypeError, KeyError, IndexError):
            raise ProviderError("provider_invalid") from None
        if output.intent not in signals or output.intent == "draft":
            raise ProviderError("provider_invalid")
        return output.intent


def configured_provider() -> Provider:
    mode = os.getenv("GOTHI_COPILOT_PROVIDER", "deterministic")
    if mode == "deterministic":
        return DeterministicProvider()
    if mode == "external" and os.getenv("GOTHI_COPILOT_ALLOW_EXTERNAL") != "1":
        raise ValueError("External Copilot provider opt-in is required.")
    return CompatibleProvider.configured(
        mode, os.getenv("GOTHI_COPILOT_ENDPOINT", ""), os.getenv("GOTHI_COPILOT_MODEL", ""),
        os.getenv("GOTHI_COPILOT_API_KEY"),
    )
