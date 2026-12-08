"""Alembic uses an explicit URL; never fall back to an existing database."""
import os
from alembic import context
from sqlalchemy import create_engine

url = os.environ.get("USFQ_DATABASE_URL")
if not url or not url.startswith("postgresql+psycopg://"):
    raise RuntimeError("USFQ_DATABASE_URL must be an explicit postgresql+psycopg URL")
if context.is_offline_mode():
    context.configure(url=url, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
