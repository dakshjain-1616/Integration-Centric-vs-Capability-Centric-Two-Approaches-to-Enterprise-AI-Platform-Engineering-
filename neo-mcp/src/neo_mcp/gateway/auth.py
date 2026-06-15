"""Gateway-level authentication and API key validation."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class ApiKey(BaseModel):
    """API key record."""
    key: str
    name: str
    role: str = "admin"
    scopes: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str | None = None
    enabled: bool = True
    rate_limit_per_minute: int = 100


class AuthResult(BaseModel):
    """Result of authentication check."""
    authenticated: bool = False
    key_name: str | None = None
    role: str | None = None
    scopes: list[str] = Field(default_factory=list)
    error: str | None = None


class AuthProvider:
    """Simple authentication provider with API key management."""

    def __init__(self) -> None:
        self._keys: dict[str, ApiKey] = {}
        self._load_from_env()

    def _load_from_env(self) -> None:
        """Load API keys from environment variables."""
        env_keys = os.environ.get("MCP_API_KEYS", "")
        if env_keys:
            for key_str in env_keys.split(","):
                key_str = key_str.strip()
                if ":" in key_str:
                    parts = key_str.split(":")
                    key = parts[0]
                    name = parts[1] if len(parts) > 1 else "env-key"
                    role = parts[2] if len(parts) > 2 else "admin"
                    self._keys[key] = ApiKey(key=key, name=name, role=role)

        # Ensure at least one default admin key
        if not self._keys:
            admin_key = os.environ.get("MCP_ADMIN_KEY", "mcp-admin-key-001")
            self._keys[admin_key] = ApiKey(
                key=admin_key,
                name="default-admin",
                role="admin",
                scopes=["*"],
            )

    def authenticate(self, token: str | None) -> AuthResult:
        """Authenticate a request with the given token."""
        if not token:
            return AuthResult(authenticated=False, error="No API key provided")

        key = self._keys.get(token)
        if not key:
            return AuthResult(authenticated=False, error="Invalid API key")

        if not key.enabled:
            return AuthResult(authenticated=False, error="API key is disabled")

        return AuthResult(
            authenticated=True,
            key_name=key.name,
            role=key.role,
            scopes=key.scopes,
        )

    def validate_scope(self, token: str, required_scope: str) -> bool:
        """Check if a token has the required scope."""
        key = self._keys.get(token)
        if not key or not key.enabled:
            return False
        if "*" in key.scopes:
            return True
        return required_scope in key.scopes

    def create_key(
        self,
        name: str,
        role: str = "viewer",
        scopes: list[str] | None = None,
    ) -> ApiKey:
        """Create a new API key."""
        key_value = f"mcp_{secrets.token_hex(16)}"
        api_key = ApiKey(
            key=key_value,
            name=name,
            role=role,
            scopes=scopes or [],
        )
        self._keys[key_value] = api_key
        return api_key

    def revoke_key(self, key: str) -> bool:
        """Revoke (disable) an API key."""
        if key in self._keys:
            self._keys[key].enabled = False
            return True
        return False

    def list_keys(self) -> list[ApiKey]:
        return list(self._keys.values())


# Global auth provider instance
_provider: AuthProvider | None = None


def get_auth_provider() -> AuthProvider:
    """Get or create the global auth provider."""
    global _provider
    if _provider is None:
        _provider = AuthProvider()
    return _provider


def require_auth(token: str | None) -> AuthResult:
    """Shortcut to authenticate a token."""
    return get_auth_provider().authenticate(token)