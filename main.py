
# (©) Shiva Tiwari | DarkFlix
# Backup: @allhty4ku | Owner: @DarkVIPown

import logging
from bot import Bot

logger = logging.getLogger(__name__)


if __name__ == "__main__":
    try:
        logger.info("⚡ DarkFlix Bot is starting...")

        Bot().run()

    except KeyboardInterrupt:
        logger.info("DarkFlix Bot stopped manually.")

    except Exception:
        logger.exception("DarkFlix Bot startup failed.")
        raise
