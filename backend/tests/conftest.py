import re
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from pydantic import SecretStr
from app.config import get_settings, SourceEnvironments
from app.main import create_app
from app.models import Base

@pytest.fixture
def application(tmp_path):
    original = get_settings()
    url = make_url(original.database_url)
    name = url.database + '_test'
    assert re.fullmatch(r'[a-z0-9_]+_test', name)
    admin = create_engine(url.set(database='postgres'), isolation_level='AUTOCOMMIT')
    with admin.connect() as connection:
        if not connection.scalar(text('SELECT 1 FROM pg_database WHERE datname=:name'), {'name': name}):
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    settings = original.model_copy(update={'seed_users': 'manaspratap.singh@5flowtech.com,Retheesh.Kumar@5flowtech.com', 'seed_user_password': SecretStr('Test-only-seed-password!'), 'app_env': 'development', 'database_url': url.set(database=name).render_as_string(hide_password=False), 'bootstrap_email': 'tester@example.com', 'bootstrap_password': 'Test-only-password-123!', 'storage_path': tmp_path / 'reports', 'sources': SourceEnvironments(), 'openai_enabled': False, 'oidc_issuer': '', 'oidc_client_id': '', 'oidc_client_secret': ''})
    app = create_app(settings, migrate=False)
    Base.metadata.drop_all(app.state.engine)
    Base.metadata.create_all(app.state.engine)
    yield app
    app.state.engine.dispose()

@pytest.fixture
def client(application):
    with TestClient(application) as client:
        yield client

@pytest.fixture
def signed_in(client):
    response = client.post('/api/auth/login', json={'email': 'tester@example.com', 'password': 'Test-only-password-123!'})
    assert response.status_code == 200
    client.headers['x-csrf-token'] = response.json()['csrfToken']
    return client
