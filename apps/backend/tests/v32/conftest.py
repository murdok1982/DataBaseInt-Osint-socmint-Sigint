"""Fixtures mínimas para la API v3.2 (sin servicios externos)."""

from __future__ import annotations

import os
from typing import Any, Iterator

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-" + "b" * 48)
os.environ.setdefault("ENVIRONMENT", "test")

from fastapi.testclient import TestClient  # noqa: E402

from app.api.deps import get_user_store  # noqa: E402
from app.api.v32_gateway import get_v32_gateway, reset_v32_gateway  # noqa: E402
from app.core.config import reset_settings_cache  # noqa: E402
from app.core.rbac import Role  # noqa: E402
from app.core.security import create_access_token, reset_hasher_cache  # noqa: E402
from app.core.users import InMemoryUserStore, UserRecord  # noqa: E402
from app.main import create_app  # noqa: E402

ADMIN_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
ANALYST_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
VIEWER_ID = "cccccccc-cccc-cccc-cccc-cccccccccccc"
VAULT_KEY = "test-vault-signing-key-32-bytes-0123456789"


@pytest.fixture(autouse=True)
def _v32_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-" + "b" * 48)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("VAULT_SIGNING_KEY", VAULT_KEY)
    monkeypatch.setenv("SIGINT_PSEUDONYM_KEY", "test-sigint-key-32-bytes-0123456789")
    reset_settings_cache()
    reset_hasher_cache()
    reset_v32_gateway()
    yield
    reset_settings_cache()
    reset_hasher_cache()
    reset_v32_gateway()


@pytest.fixture
def users() -> InMemoryUserStore:
    return InMemoryUserStore(
        users=[
            UserRecord(id=ADMIN_ID, username="admin", password_hash="x", role=Role.ADMIN),
            UserRecord(id=ANALYST_ID, username="analyst", password_hash="x", role=Role.ANALYST),
            UserRecord(id=VIEWER_ID, username="viewer", password_hash="x", role=Role.VIEWER),
        ]
    )


@pytest.fixture
def app(users: InMemoryUserStore) -> Iterator[Any]:
    application = create_app()
    application.dependency_overrides[get_user_store] = lambda: users
    try:
        yield application
    finally:
        application.dependency_overrides.clear()


@pytest.fixture
def client(app: Any) -> Any:
    return TestClient(app)


@pytest.fixture
def tokens() -> dict[Role, str]:
    return {
        Role.ADMIN: create_access_token(ADMIN_ID, Role.ADMIN.value),
        Role.ANALYST: create_access_token(ANALYST_ID, Role.ANALYST.value),
        Role.VIEWER: create_access_token(VIEWER_ID, Role.VIEWER.value),
    }


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def gateway() -> Any:
    return get_v32_gateway()
