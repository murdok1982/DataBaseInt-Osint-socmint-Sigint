"""Pseudonimización de selectores sensibles.

Reglas (``.factory/SPEC.md`` REQ-11/AC-20):

* prohibido usar un hash simple (SHA-256 sin clave) de teléfonos, correos,
  IMSI/IMEI/MSISDN o MAC como sustituto de protección;
* se usa **HMAC-SHA256 con una clave de al menos 16 bytes** y un ``context``
  que separa dominios (p. ej. ``msisdn`` vs ``imsi``);
* la comparación de tokens es en tiempo constante;
* la máscara se muestra al analista, el token se usa para deduplicar/buscar.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass

MIN_KEY_BYTES = 16
_TOKEN_PREFIX = "p1_"


def require_key(key: str | bytes) -> bytes:
    """Normaliza y valida la clave de pseudonimización.

    :raises ValueError: si es demasiado corta.
    """
    raw = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    if len(raw) < MIN_KEY_BYTES:
        raise ValueError(
            f"La clave de pseudonimización debe tener al menos {MIN_KEY_BYTES} bytes."
        )
    return raw


def keyed_hash(value: str, key: str | bytes, *, context: str) -> str:
    """HMAC-SHA256 truncado a 32 bytes, codificado en base64url.

    El ``context`` evita colisiones entre dominios: el mismo valor en dominios
    distintos produce tokens distintos.
    """
    secret = require_key(key)
    message = f"{(context or 'default').strip().lower()}\x1f{value.strip()}".encode(
        "utf-8"
    )
    digest = hmac.new(secret, message, hashlib.sha256).digest()
    return _TOKEN_PREFIX + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def tokens_equal(left: str, right: str) -> bool:
    """Comparación en tiempo constante de dos tokens."""
    return hmac.compare_digest(left, right)


_DIGITS = re.compile(r"\d")
_EMAIL = re.compile(r"^([^@\s])[^@\s]*(@[^@\s]+)$")
_IPV4 = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


def mask_selector(value: str, *, kind: str = "") -> str:
    """Devuelve una máscara legible sin revelar el selector completo.

    Se conserva el dominio en correos, los dos primeros octetos en IPv4 y los
    últimos dígitos en identificadores numéricos (suficiente para que el
    analista reconozca el dato sin exponerlo). Nunca devuelve el valor original.
    """
    text = (value or "").strip()
    if not text:
        return ""
    normalized_kind = (kind or "").strip().upper()

    match = _EMAIL.match(text)
    if normalized_kind == "EMAIL" or match:
        if match:
            return f"{match.group(1)}***{match.group(2)}"
        local, _, domain = text.partition("@")
        return f"{(local[:1] or '*')}***@{domain or '***'}"

    match = _IPV4.match(text)
    if normalized_kind in {"IP", "IPV4"} or match:
        if match:
            return f"{match.group(1)}.{match.group(2)}.***.***"
        return "***.***.***.***"

    if normalized_kind == "MAC_ADDRESS" or re.fullmatch(r"[0-9A-Fa-f:.-]{11,17}", text):
        compact = re.sub(r"[^0-9A-Fa-f]", "", text).upper()
        if len(compact) >= 8:
            return f"**:**:**:**:{compact[-4:-2]}:{compact[-2:]}"

    digits = _DIGITS.findall(text)
    if digits:
        tail = "".join(digits[-4:])
        masked = "*" * max(0, len(digits) - 4)
        if normalized_kind in {"MSISDN", "PHONE"}:
            return f"+{masked}{tail}" if text.startswith("+") else f"{masked}{tail}"
        return f"{masked}{tail}"

    if len(text) <= 2:
        return "*" * len(text)
    return f"{text[0]}{'*' * (len(text) - 2)}{text[-1]}"


@dataclass(frozen=True)
class Pseudonym:
    """Par máscara + token seguro para un selector."""

    kind: str
    masked: str
    token: str

    def __post_init__(self) -> None:
        if not self.masked:
            raise ValueError("La máscara no puede estar vacía.")
        if not self.token.startswith(_TOKEN_PREFIX):
            raise ValueError("Token de pseudonimización inválido.")


class Pseudonymizer:
    """Pseudonimizador con clave obligatoria y dominio explícito."""

    def __init__(self, key: str | bytes) -> None:
        self._key = require_key(key)

    def pseudonymize(self, value: str, *, kind: str) -> Pseudonym:
        """Genera máscara y token para ``value`` en el dominio ``kind``."""
        if not (value or "").strip():
            raise ValueError("El selector no puede estar vacío.")
        normalized_kind = (kind or "GENERIC").strip().upper()
        return Pseudonym(
            kind=normalized_kind,
            masked=mask_selector(value, kind=normalized_kind),
            token=keyed_hash(value, self._key, context=normalized_kind),
        )

    def matches(self, value: str, token: str, *, kind: str) -> bool:
        """Comprueba si ``value`` corresponde a ``token`` en el dominio ``kind``."""
        expected = keyed_hash(value, self._key, context=(kind or "GENERIC").upper())
        return tokens_equal(expected, token)


__all__ = [
    "MIN_KEY_BYTES",
    "Pseudonym",
    "Pseudonymizer",
    "keyed_hash",
    "mask_selector",
    "require_key",
    "tokens_equal",
]
