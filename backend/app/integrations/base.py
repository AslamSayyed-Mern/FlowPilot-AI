from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class IntegrationManifest:
    provider_key: str
    display_name: str
    auth_type: str  # oauth2 | api_token | webhook
    description: str
    supported_triggers: list[str] = field(default_factory=list)
    supported_actions: list[str] = field(default_factory=list)
    config_fields: list[dict[str, Any]] = field(default_factory=list)


class ConnectorAdapter(Protocol):
    manifest: IntegrationManifest

    async def test_connection(self, credentials: dict[str, Any]) -> dict[str, Any]: ...
    async def execute_action(
        self,
        action: str,
        config: dict[str, Any],
        context: dict[str, Any],
        credentials: dict[str, Any] | None = None,
        *,
        use_mock: bool = False,
    ) -> dict[str, Any]: ...
