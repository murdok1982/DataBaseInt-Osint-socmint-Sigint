"""Proveedores de LLM independientes del fabricante (local-first)."""

from __future__ import annotations

import json
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Protocol, runtime_checkable

try:  # pragma: no cover - httpx es dependencia de producción/tests
    import httpx
except Exception:  # pragma: no cover
    httpx = None  # type: ignore[assignment]


class ProviderError(RuntimeError):
    """Error del proveedor de inferencia."""


class ProviderUnavailable(ProviderError):
    """El proveedor no está instalado, configurado o accesible."""


@dataclass(frozen=True)
class LLMRequest:
    prompt: str
    system: str = ""
    max_tokens: int = 2048
    temperature: float = 0.0
    timeout_s: float = 30.0

    def __post_init__(self) -> None:
        if not (self.prompt or "").strip():
            raise ValueError("El prompt no puede estar vacío.")
        if not 0 < int(self.max_tokens) <= 32000:
            raise ValueError("max_tokens fuera de rango.")
        if not 0.0 <= float(self.temperature) <= 2.0:
            raise ValueError("temperature fuera de rango.")
        if float(self.timeout_s) <= 0:
            raise ValueError("timeout_s debe ser > 0.")


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    tokens_used: int = 0
    latency_ms: float = 0.0


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    model: str

    def complete(self, request: LLMRequest) -> LLMResponse: ...


def estimate_tokens(text: str) -> int:
    """Estimación conservadora (4 caracteres ≈ 1 token)."""
    return max(1, (len(text or "") + 3) // 4)


class EchoProvider:
    """Proveedor determinista para tests y modo offline.

    No es un modelo: devuelve el texto configurado. Sirve para validar el
    pipeline (guardrails, esquema, presupuesto) sin enviar datos a terceros.
    """

    name = "echo"

    def __init__(self, response_text: str = "", *, model: str = "echo-local") -> None:
        self.response_text = response_text
        self.model = model

    def complete(self, request: LLMRequest) -> LLMResponse:
        started = time.perf_counter()
        text = self.response_text or request.prompt
        return LLMResponse(
            text=text,
            provider=self.name,
            model=self.model,
            tokens_used=estimate_tokens(request.system + text),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )


def _safe_base_url(value: str) -> str:
    parsed = urllib.parse.urlparse((value or "").strip())
    if parsed.scheme not in {"http", "https"}:
        raise ProviderUnavailable("La URL del proveedor debe usar http/https.")
    if parsed.username or parsed.password:
        raise ProviderUnavailable("La URL no puede incluir credenciales.")
    if not parsed.hostname:
        raise ProviderUnavailable("La URL del proveedor no tiene host.")
    return value.rstrip("/")


class OllamaProvider:
    """Cliente mínimo de Ollama (``/api/generate``)."""

    name = "ollama"

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "llama3.1",
    ) -> None:
        if httpx is None:  # pragma: no cover
            raise ProviderUnavailable("httpx no está instalado.")
        self.base_url = _safe_base_url(base_url)
        self.model = model

    def complete(self, request: LLMRequest) -> LLMResponse:
        if httpx is None:  # pragma: no cover
            raise ProviderUnavailable("httpx no está instalado.")
        payload = {
            "model": self.model,
            "prompt": request.prompt,
            "system": request.system,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=request.timeout_s,
            )
            response.raise_for_status()
            body = response.json()
        except Exception as exc:  # noqa: BLE001 - se traduce a error de dominio
            raise ProviderUnavailable(f"Ollama no disponible: {exc}") from exc
        return LLMResponse(
            text=str(body.get("response") or ""),
            provider=self.name,
            model=self.model,
            tokens_used=int(body.get("eval_count") or estimate_tokens(str(body.get("response") or ""))),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )


class OpenAICompatibleProvider:
    """Cliente de APIs compatibles con OpenAI (vLLM, llama.cpp server, etc.)."""

    name = "openai-compatible"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str = "",
    ) -> None:
        if httpx is None:  # pragma: no cover
            raise ProviderUnavailable("httpx no está instalado.")
        self.base_url = _safe_base_url(base_url)
        self.model = model
        self.api_key = api_key

    def complete(self, request: LLMRequest) -> LLMResponse:
        if httpx is None:  # pragma: no cover
            raise ProviderUnavailable("httpx no está instalado.")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.prompt},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                headers=headers,
                timeout=request.timeout_s,
            )
            response.raise_for_status()
            body = response.json()
        except Exception as exc:  # noqa: BLE001
            raise ProviderUnavailable(f"Proveedor compatible no disponible: {exc}") from exc
        choices = body.get("choices") or []
        text = ""
        if choices:
            text = str((choices[0].get("message") or {}).get("content") or "")
        usage = body.get("usage") or {}
        return LLMResponse(
            text=text,
            provider=self.name,
            model=self.model,
            tokens_used=int(usage.get("total_tokens") or estimate_tokens(text)),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )


def provider_from_env(env: Mapping[str, str]) -> LLMProvider:
    """Selecciona proveedor; por defecto ``echo`` (local, sin red)."""
    kind = (env.get("LLM_PROVIDER") or "echo").strip().lower()
    if kind in {"echo", "local", "offline"}:
        return EchoProvider(env.get("LLM_OFFLINE_RESPONSE", ""))
    if kind == "ollama":
        return OllamaProvider(
            base_url=env.get("LLM_BASE_URL") or "http://127.0.0.1:11434",
            model=env.get("LLM_MODEL") or "llama3.1",
        )
    if kind in {"openai", "openai-compatible", "vllm", "llama.cpp"}:
        base_url = env.get("LLM_BASE_URL") or ""
        if not base_url:
            raise ProviderUnavailable(
                "LLM_BASE_URL es obligatoria para proveedores compatibles."
            )
        return OpenAICompatibleProvider(
            base_url=base_url,
            model=env.get("LLM_MODEL") or "local-model",
            api_key=env.get("LLM_API_KEY") or "",
        )
    raise ProviderUnavailable(f"Proveedor LLM no soportado: {kind}")


__all__ = [
    "EchoProvider",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "ProviderError",
    "ProviderUnavailable",
    "estimate_tokens",
    "provider_from_env",
]
