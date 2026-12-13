from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import Settings


def database(settings: Settings):
    engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=10, max_overflow=5)
    return engine, sessionmaker(engine, expire_on_commit=False)
