import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
import logging
from ..config import settings

logger = logging.getLogger(__name__)

class DatabasePool:
    def __init__(self):
        self.engine = None
        self.session_factory = None
        
    async def initialize(self):
        """Initialize database connection pool"""
        try:
            # FIX (issue 1 of 3): The original code constructed the URL from individual
            # settings attributes that don't exist (supabase_db_user, supabase_db_password,
            # supabase_db_host, supabase_db_port, supabase_db_name). This always raised
            # AttributeError, causing every DB operation to fall back to mock data.
            # The correct approach is to use settings.database_url which is already
            # configured via the DATABASE_URL environment variable in docker-compose.yml,
            # and convert the scheme from "postgresql://" to "postgresql+asyncpg://" for
            # async support.
            base_url = settings.database_url
            database_url = base_url.replace("postgresql://", "postgresql+asyncpg://", 1)
            
            # FIX (issue 2 of 3): Removed `poolclass=QueuePool`. QueuePool is a
            # synchronous-only pool class and raises an error when paired with an async
            # engine. Omitting poolclass lets SQLAlchemy auto-select AsyncAdaptedQueuePool
            # which is the correct async-compatible pool.
            self.engine = create_async_engine(
                database_url,
                pool_size=20,
                max_overflow=30,
                pool_pre_ping=True,
                pool_recycle=3600,
                echo=False
            )
            
            self.session_factory = async_sessionmaker(
                bind=self.engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            
            logger.info("✅ Database connection pool initialized")
            
        except Exception as e:
            logger.error(f"❌ Database pool initialization failed: {e}")
            self.engine = None
            self.session_factory = None
    
    async def close(self):
        """Close database connections"""
        if self.engine:
            await self.engine.dispose()
    
    # FIX (issue 3 of 3): Changed from `async def` to plain `def`.
    # session_factory() returns an AsyncSession which is already an async
    # context manager. Declaring this method as `async` meant callers had to
    # deal with a coroutine that doesn't support `async with`, breaking the
    # `async with db_pool.get_session() as session:` pattern in reservations.py.
    def get_session(self) -> AsyncSession:
        """Get database session from pool"""
        if not self.session_factory:
            raise Exception("Database pool not initialized")
        return self.session_factory()

# Global database pool instance
db_pool = DatabasePool()

async def get_db_session() -> AsyncSession:
    """Dependency to get database session"""
    async with db_pool.get_session() as session:
        yield session
