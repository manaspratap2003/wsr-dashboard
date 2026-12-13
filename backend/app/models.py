from uuid import uuid4

from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    oidc_subject: Mapped[str | None] = mapped_column(String(512), unique=True, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuthSession(Base):
    __tablename__ = 'auth_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    csrf_token: Mapped[str] = mapped_column(String(64))
    method: Mapped[str] = mapped_column(String(10))
    expires_at: Mapped[float] = mapped_column(Float, index=True)


class LoginAttempt(Base):
    __tablename__ = 'login_attempts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    identifier: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[float] = mapped_column(Float, index=True)


class SourceConnection(Base):
    __tablename__ = 'source_connections'
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(180))
    initials: Mapped[str] = mapped_column(String(4))
    color: Mapped[str] = mapped_column(String(20))
    url: Mapped[str] = mapped_column(String(500), default='')
    scope: Mapped[str] = mapped_column(String(500), default='')
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    credential_cipher: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_type: Mapped[str] = mapped_column(String(20), default='bearer')
    username: Mapped[str] = mapped_column(String(254), default='')
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_pull_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    health_status: Mapped[str] = mapped_column(String(20), default='unknown')
    health_checked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    health_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    health_message: Mapped[str | None] = mapped_column(String(200), nullable=True)


class Workstream(Base):
    __tablename__ = 'workstreams'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    short: Mapped[str] = mapped_column(String(4))
    color: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(300))
    owner: Mapped[str] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(80))
    health: Mapped[str] = mapped_column(String(30), default='On track')
    progress: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    position: Mapped[int] = mapped_column(Integer, default=0)


class ReportPeriod(Base):
    __tablename__ = 'report_periods'
    period: Mapped[str] = mapped_column(String(10), primary_key=True)
    notes: Mapped[str] = mapped_column(Text, default='')
    focus: Mapped[str] = mapped_column(Text, default='')
    resolved: Mapped[list] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    dataset: Mapped[dict] = mapped_column(JSON, default=dict)


class SourceSnapshot(Base):
    __tablename__ = 'source_snapshots'
    __table_args__ = (UniqueConstraint('source_id', 'period'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey('source_connections.id'))
    period: Mapped[str] = mapped_column(ForeignKey('report_periods.period'))
    source_version: Mapped[int] = mapped_column(Integer)
    run_id: Mapped[str] = mapped_column(String(36))
    pulled_at: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)


class PullRun(Base):
    __tablename__ = 'pull_runs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    period: Mapped[str] = mapped_column(String(10))
    active_key: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='running')
    phase: Mapped[str] = mapped_column(String(20), default='fetching')
    started_at: Mapped[float] = mapped_column(Float)
    finished_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    results: Mapped[list] = mapped_column(JSON, default=list)


class SavedReport(Base):
    __tablename__ = 'saved_reports'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    title: Mapped[str] = mapped_column(String(100))
    period: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default='creating')
    snapshot: Mapped[dict] = mapped_column(JSON)
    selection: Mapped[list] = mapped_column(JSON)
    digest: Mapped[str | None] = mapped_column(String(64), nullable=True)


class AzureAccount(Base):
    __tablename__ = 'azure_accounts'
    __table_args__ = (UniqueConstraint('user_id', 'workstream_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    workstream_id: Mapped[str] = mapped_column(String(20))
    credential_cipher: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    health_status: Mapped[str] = mapped_column(String(20), default='unknown')
    checked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
