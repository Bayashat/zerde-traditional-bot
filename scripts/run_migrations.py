import asyncio
import logging
import os
import subprocess

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 这是一个你在全宇宙独一无二的锁 ID (可以随便写一个大整数)
MIGRATION_LOCK_ID = 88889999


async def run_migrations_with_lock():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        logger.error("DATABASE_URL is not set!")
        return

    # 替换前缀以适配 SQLAlchemy asyncpg
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)

    engine = create_async_engine(db_url)

    async with engine.begin() as conn:
        logger.info("Waiting to acquire PostgreSQL advisory lock...")
        # 1. 尝试获取排他锁 (如果别的机器拿了，这里会一直阻塞等待)
        await conn.execute(text(f"SELECT pg_advisory_xact_lock({MIGRATION_LOCK_ID})"))

        logger.info("Lock acquired! Running Alembic migrations...")
        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = os.getcwd()

            # 2. 抢到锁后，执行真正的迁移命令
            # 必须用 synchronous subprocess 因为 alembic 是同步工具
            result = subprocess.run(
                ["python", "-m", "alembic", "upgrade", "head"], capture_output=True, text=True, check=True, env=env
            )
            logger.info(result.stdout)
            logger.info("Migrations completed successfully.")
        except subprocess.CalledProcessError as e:
            logger.error(f"Migration failed!\n{e.stderr}")
            raise
        # 3. async with 结束时，事务提交，锁会自动释放！


if __name__ == "__main__":
    asyncio.run(run_migrations_with_lock())
