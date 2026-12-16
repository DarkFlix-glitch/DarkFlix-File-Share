
# (©) Shiva Tiwari | DARKFLIX
# Owner: @DarkVIPown
# Backup: @allhty4ku

import logging

from aiohttp import web
from .route import routes

logger = logging.getLogger(__name__)


async def web_server():
    """Create and configure the DarkFlix web application."""

    try:
        web_app = web.Application(
            client_max_size=30_000_000
        )

        web_app.add_routes(routes)

        logger.info("DarkFlix web application configured successfully.")

        return web_app

    except Exception:
        logger.exception("DarkFlix web application setup failed.")
        raise
