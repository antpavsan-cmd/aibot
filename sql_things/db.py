from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# Строка подключения к вашей базе aibot
DATABASE_URL = DATABASE_URL = "postgresql+asyncpg://postgres:123@127.0.0.1:5432/aibot"

engine = create_async_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1800)
async_session = async_sessionmaker(engine, expire_on_commit=False)
