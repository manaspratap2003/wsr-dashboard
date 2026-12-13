from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator, model_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)


class LoginInput(InputModel):
    email: EmailStr
    password: SecretStr = Field(max_length=1024)


class SourceInput(InputModel):
    url: str = Field(max_length=500)
    scope: str = Field(min_length=1, max_length=500)
    authType: Literal['bearer', 'basic', 'pat'] = 'bearer'
    username: str = Field(default='', max_length=254)
    secret: SecretStr | None = Field(default=None, max_length=16000)
    clearSecret: bool = False
    version: int = Field(ge=1)

    @field_validator('url')
    @classmethod
    def validate_url(cls, value):
        from urllib.parse import urlparse
        parsed = urlparse(value)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Use an HTTPS base URL without credentials, a query or a fragment')
        return value.rstrip('/')


class WorkstreamInput(InputModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default='', max_length=300)
    owner: str = Field(min_length=1, max_length=100)
    source: Literal['Azure DevOps']
    health: Literal['On track', 'Needs attention'] = 'On track'
    progress: int = Field(default=0, ge=0, le=100)
    color: Literal['blue', 'indigo', 'purple', 'green', 'orange'] = 'blue'
    version: int | None = Field(default=None, ge=1)


class DraftInput(InputModel):
    version: int = Field(ge=1)
    notes: str = Field(max_length=5000)
    focus: str = Field(max_length=5000)
    resolved: list[Literal['capacity', 'cycle']] = Field(default_factory=list, max_length=5)
    ai_draft: dict | None = None
    speaker_notes: dict[str, str] | None = None

    @field_validator('resolved')
    @classmethod
    def unique_checks(cls, value):
        return list(dict.fromkeys(value))


class PullInput(InputModel):
    period: date
    sources: list[Literal['ado']] | None = Field(default=None, min_length=1, max_length=1)


class ExportInput(InputModel):
    period: date
    title: str = Field(min_length=1, max_length=100)
    selection: list[int] = Field(min_length=1)
    slide_ids: list[str] | None = None

    @field_validator('selection')
    @classmethod
    def valid_selection(cls, values):
        if any(value < 0 for value in values) or len(set(values)) != len(values):
            raise ValueError('Select unique nonnegative slide indices')
        return sorted(values)


class Ticket(InputModel):
    external_id: str = Field(min_length=1, max_length=200)
    workstream_id: str = Field(min_length=1, max_length=36)
    canonical_id: str | None = Field(default=None, max_length=200)
    title: str = Field(default='', max_length=1024)
    work_item_type: str | None = Field(default=None, max_length=200)
    source_state: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=1000)
    area_path: str | None = Field(default=None, max_length=1000)
    iteration_path: str | None = Field(default=None, max_length=1000)
    kind: Literal['ticket', 'incident', 'defect', 'request'] = 'ticket'
    state: Literal['open', 'active', 'waiting', 'completed', 'cancelled', 'unknown']
    created_at: AwareDatetime
    started_at: AwareDatetime | None = None
    closed_at: AwareDatetime | None = None
    severity: int | None = Field(default=None, ge=1, le=4)
    client: str | None = Field(default=None, max_length=100)
    client_visible: bool = False
    sla_breached: bool = False
    production: bool = False
    release: str | None = Field(default=None, max_length=80)
    active_seconds: float | None = Field(default=None, ge=0)
    changed_at: AwareDatetime | None = None
    assigned_to: str | None = None
    priority: int | None = None
    tags: list[str] = Field(default_factory=list)
    reason: str | None = Field(default=None, max_length=500)
    parent_id: int | None = None
    severity_name: str | None = Field(default=None, max_length=100)
    story_points: float | None = Field(default=None, ge=0)
    board_column: str | None = Field(default=None, max_length=200)
    board_lane: str | None = Field(default=None, max_length=200)
    board_done: bool | None = None
    time_in_state_seconds: float | None = Field(default=None, ge=0)
    customer_classified: bool = False
    customer_name: str | None = Field(default=None, max_length=200)

    @field_validator('closed_at')
    @classmethod
    def closed_after_created(cls, value, info):
        if value is not None and value < info.data['created_at']:
            raise ValueError('closed_at must be after created_at')
        return value


    @model_validator(mode='after')
    def valid_lifecycle(self):
        if self.started_at and self.started_at < self.created_at:
            raise ValueError('started_at must be after created_at')
        if self.closed_at and self.started_at and self.closed_at < self.started_at:
            raise ValueError('closed_at must be after started_at')
        if self.state == 'completed' and not self.closed_at:
            raise ValueError('Completed records require closed_at')
        if self.state in {'open', 'active', 'waiting'} and self.closed_at:
            raise ValueError('Reopened records must clear their previous closed_at')
        if self.active_seconds is not None:
            if not self.started_at or not self.closed_at:
                raise ValueError('Active time requires started_at and closed_at')
            if self.active_seconds > (self.closed_at - self.started_at).total_seconds():
                raise ValueError('Active time cannot exceed elapsed time')
        return self


class EffortEntry(InputModel):
    external_id: str = Field(min_length=1, max_length=200)
    workstream_id: str = Field(min_length=1, max_length=36)
    date: date
    activity: str = Field(min_length=1, max_length=80)
    hours: float = Field(ge=0, le=168)


class QualityData(InputModel):
    caught: int = Field(ge=0)
    escaped: int = Field(ge=0)
    cases: int = Field(ge=0)
    automated_cases: int = Field(ge=0)
    flaky_runs: int = Field(ge=0)
    total_runs: int = Field(ge=0)


    @model_validator(mode='after')
    def valid_totals(self):
        if self.automated_cases > self.cases or self.flaky_runs > self.total_runs:
            raise ValueError('Part counts cannot exceed their totals')
        return self


class CapacityData(InputModel):
    available_hours: float = Field(ge=0)
    worked_hours: float = Field(ge=0)
    onboarded: int = Field(default=0, ge=0)
    contractors: int = Field(default=0, ge=0)
    attrition: int = Field(default=0, ge=0)


class PullBatch(InputModel):
    """One complete authoritative source snapshot, normalized by an adapter."""
    complete: Literal[True]
    capabilities: list[Literal['tickets', 'incidents', 'quality', 'effort', 'capacity', 'clients', 'releases']]
    warnings: list[str] = Field(default_factory=list, max_length=20)
    stale_workstreams: list[str] = Field(default_factory=list, max_length=100)
    covered_workstreams: list[str] = Field(default_factory=list, max_length=100)
    snapshot_cutoff: AwareDatetime | None = None
    tickets: list[Ticket] = Field(default_factory=list, max_length=100000)
    effort: list[EffortEntry] = Field(default_factory=list, max_length=100000)
    quality: QualityData | None = None
    quality_by_workstream: dict[str, QualityData] = Field(default_factory=dict, max_length=100)
    capacity: CapacityData | None = None

    @field_validator('tickets', 'effort')
    @classmethod
    def unique_records(cls, records):
        keys = [record.external_id for record in records]
        if len(keys) != len(set(keys)):
            raise ValueError('The adapter returned duplicate source record IDs')
        return records
