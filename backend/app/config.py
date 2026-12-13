from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from pydantic import BaseModel, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_ROOT = Path(__file__).resolve().parents[1]


class SourceEnvironment(BaseModel):
    enabled: bool = False
    url: str = ''
    scope: str = ''
    auth_type: str = 'bearer'
    username: str = ''
    token: SecretStr = SecretStr('')

    @model_validator(mode='after')
    def valid_connection(self):
        from urllib.parse import urlparse
        if self.enabled:
            parsed = urlparse(self.url)
            if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or not self.scope:
                raise ValueError('Enabled sources require an HTTPS base URL and reporting scope')
        if self.auth_type not in {'bearer', 'basic', 'pat'}:
            raise ValueError('Source auth_type must be bearer, basic or pat')
        return self


class SourceEnvironments(BaseModel):
    ado: SourceEnvironment = Field(default_factory=SourceEnvironment)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT.parent / '.env', env_nested_delimiter='__', extra='ignore', hide_input_in_errors=True)

    app_env: str = 'development'
    database_url: str = ''
    database_host: str = '127.0.0.1'
    database_port: int = 5433
    postgres_db: str = 'wsr'
    postgres_user: str = 'wsr'
    postgres_password: str = ''
    sources: SourceEnvironments = Field(default_factory=SourceEnvironments)
    session_secret: str = Field(min_length=32)
    credential_key: str
    bootstrap_email: str = ''
    bootstrap_name: str = 'Report owner'
    bootstrap_password: str = ''
    seed_users: str = ''
    seed_user_password: SecretStr = SecretStr('')
    frontend_origin: str = 'http://localhost:7777'
    public_base_url: str = 'http://localhost:7777'
    cookie_secure: bool = False
    session_hours: int = Field(default=24, ge=1, le=168)
    report_timezone: str = 'Asia/Kolkata'
    seed_demo_data: bool = True
    pull_timeout_seconds: int = Field(default=90, ge=5, le=600)
    oidc_issuer: str = ''
    oidc_client_id: str = ''
    oidc_client_secret: str = ''
    oidc_allowed_domains: str = ''
    health_max_age_seconds: int = Field(default=300, ge=30, le=3600)
    node_bin: str = 'node'
    storage_path: Path = BACKEND_ROOT / 'storage'

    # OpenAI integration (backend-only, Chat Completions, store: false)
    openai_api_key: SecretStr = SecretStr('')
    openai_model: str = 'gpt-4o-mini'
    openai_enabled: bool = False

    # Per-project Azure Board settings & Customer Ticket Classification Rules
    azure_df_team: str = ''
    azure_df_board: str = ''
    azure_df_customer_rule: str = ''
    azure_mb_team: str = ''
    azure_mb_board: str = ''
    azure_mb_customer_rule: str = ''

    @property
    def ai_active(self) -> bool:
        return bool(self.openai_enabled and self.openai_api_key.get_secret_value().strip())

    @property
    def sso_enabled(self) -> bool:
        return bool(self.oidc_issuer and self.oidc_client_id and self.oidc_client_secret)

    @property
    def allowed_origins(self) -> set[str]:
        origins = {self.frontend_origin.rstrip('/')}
        if self.app_env == 'development':
            origins.update({'http://localhost:7777', 'http://127.0.0.1:7777', 'http://localhost:8000', 'http://127.0.0.1:8000'})
        return origins

    @model_validator(mode='after')
    def validate_settings(self):
        if not self.database_url:
            self.database_url = URL.create('postgresql+psycopg', username=self.postgres_user, password=self.postgres_password, host=self.database_host, port=self.database_port, database=self.postgres_db).render_as_string(hide_password=False)
        Fernet(self.credential_key.encode())
        ZoneInfo(self.report_timezone)
        if self.app_env == 'production' and not self.cookie_secure:
            raise ValueError('COOKIE_SECURE must be enabled in production')
        if not self.database_url.startswith('postgresql'):
            raise ValueError('DATABASE_URL must point to PostgreSQL')
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
