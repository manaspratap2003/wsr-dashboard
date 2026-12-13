"""Unit tests for seeded user bootstrapping and config behavior."""
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.models import Base, User
from app.security import passwords
from app.services.workspace import bootstrap


def test_bootstrap_seeds_requested_accounts_idempotently(tmp_path):
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    settings = Settings(
        _env_file=None,
        app_env='development',
        database_url='postgresql+psycopg://wsr:pass@127.0.0.1:5433/wsr',
        session_secret='test-session-secret-with-at-least-32-chars',
        credential_key=Fernet.generate_key().decode(),
        storage_path=tmp_path,
        seed_demo_data=False,
        seed_users='manaspratap.singh@5flowtech.com:Manas Pratap Singh,Retheesh.Kumar@5flowtech.com:Retheesh Kumar',
        seed_user_password=SecretStr('Test-only-seed-password!'),
    )

    with factory() as db:
        bootstrap(db, settings, passwords.hash)

    with factory() as db:
        users = {u.email: u for u in db.scalars(select(User))}
        assert 'manaspratap.singh@5flowtech.com' in users
        assert 'retheesh.kumar@5flowtech.com' in users
        assert passwords.verify('Test-only-seed-password!', users['manaspratap.singh@5flowtech.com'].password_hash)
        assert passwords.verify('Test-only-seed-password!', users['retheesh.kumar@5flowtech.com'].password_hash)

        # Custom password hash in DB must be preserved on subsequent bootstrap runs
        users['manaspratap.singh@5flowtech.com'].password_hash = passwords.hash('CustomPassword99!')
        db.commit()

    with factory() as db:
        bootstrap(db, settings, passwords.hash)

    with factory() as db:
        updated = db.scalar(select(User).where(User.email == 'manaspratap.singh@5flowtech.com'))
        assert passwords.verify('CustomPassword99!', updated.password_hash)

    engine.dispose()
