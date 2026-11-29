from __future__ import annotations
import os
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

# Load .env if present (project root)
load_dotenv(Path(__file__).parents[2] / '.env')

_raw_url = os.getenv(
    'DATABASE_URL',
    'postgresql+asyncpg://postgres:postgres@localhost:5432/postgres'
)

# Normalize the URL to always use asyncpg driver (handles plain postgresql:// URLs)
DATABASE_URL = _raw_url.replace('postgresql://', 'postgresql+asyncpg://', 1) \
    if _raw_url.startswith('postgresql://') else _raw_url

from urllib.parse import urlparse, urlencode, parse_qs, urlunparse

# Strip query params that asyncpg doesn't support and extract ssl flag
_parsed = urlparse(DATABASE_URL)
_query_params = parse_qs(_parsed.query)
_ssl = _query_params.get('sslmode', ['disable'])[0] != 'disable'

# Rebuild URL without query params (asyncpg handles ssl via connect_args)
_clean_url = urlunparse(_parsed._replace(query=''))

engine: AsyncEngine = create_async_engine(
    _clean_url,
    echo=os.getenv('SQL_ECHO', '').lower() in {'1', 'true', 'yes'},
    pool_pre_ping=True,
    connect_args={'ssl': _ssl} if _ssl else {},
)
AsyncSessionLocal = sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)

Base = declarative_base()

# Dependency for FastAPI routes
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
