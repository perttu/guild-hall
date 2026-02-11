"""ARQ worker settings and configuration."""

import structlog
from arq.connections import RedisSettings

logger = structlog.get_logger(__name__)


async def on_startup(ctx: dict[str, object]) -> None:
    """Called when the worker starts up."""
    logger.info("Worker starting up")


async def on_shutdown(ctx: dict[str, object]) -> None:
    """Called when the worker shuts down."""
    logger.info("Worker shutting down")


async def worker_health_check(ctx: dict[str, object]) -> str:
    """Simple health check function for the worker.

    This ensures ARQ has at least one function registered.
    Can be removed once actual job functions are added.
    """
    logger.debug("Worker health check")
    return "healthy"


# ARQ WorkerSettings class
class WorkerSettings:
    """ARQ worker configuration.

    This defines how the worker connects to Redis and what jobs it can process.
    Currently configured with minimal settings for V1.
    """

    # Redis connection (default for development)
    redis_settings = RedisSettings.from_dsn("redis://redis:6379/0")

    # Worker configuration
    max_jobs = 10
    job_timeout = 300  # 5 minutes
    keep_result = 3600  # Keep results for 1 hour

    # Startup/shutdown hooks
    on_startup = on_startup
    on_shutdown = on_shutdown

    # Job functions (health check only for now - actual jobs will be added in future stories)
    functions = [worker_health_check]

    # Health check interval
    health_check_interval = 60
