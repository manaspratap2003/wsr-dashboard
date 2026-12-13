from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, Literal, Callable, Awaitable
from pydantic import BaseModel

from ..schemas import PullBatch


class HealthResult(BaseModel):
    status: Literal['healthy', 'degraded', 'unreachable', 'unknown']


class ConnectorUnavailable(Exception):
    pass


@dataclass(frozen=True)
class PullContext:
    source_id: str
    base_url: str
    scope: str
    auth_type: str
    username: str
    period: str
    window_start: datetime
    window_end: datetime
    workstream_ids: tuple[str, ...]
    credential: str | None = field(default=None, repr=False)
    report_progress: Callable[[int], Awaitable[None]] | None = field(default=None, repr=False)


class Connector(Protocol):
    async def health(self, context: PullContext) -> HealthResult:
        """Check provider reachability/authentication without fetching reporting records."""
        ...

    async def pull(self, context: PullContext) -> PullBatch:
        """Fetch all pages now. Include open backlog and six weeks of lifecycle data.

        Return only after every required page succeeds. Apply the requested scope,
        normalize source state and preserve IDs. Never return a partial batch as
        complete. The caller sets a deadline around this coroutine.
        """
        ...


class ConnectorRegistry:
    def __init__(self):
        self._adapters: dict[str, Connector] = {}

    def register(self, source_id: str, connector: Connector):
        self._adapters[source_id] = connector

    def ready(self, source_id: str) -> bool:
        return source_id in self._adapters

    async def pull(self, context: PullContext) -> PullBatch:
        adapter = self._adapters.get(context.source_id)
        if adapter is None:
            raise ConnectorUnavailable('API adapter is not integrated yet.')
        result = await adapter.pull(context)
        return PullBatch.model_validate(result)

    async def health(self, context: PullContext) -> HealthResult:
        adapter = self._adapters.get(context.source_id)
        if adapter is None or not callable(getattr(adapter, 'health', None)):
            return HealthResult(status='unknown')
        return HealthResult.model_validate(await adapter.health(context))
