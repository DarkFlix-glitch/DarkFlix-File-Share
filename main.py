
# (©) Shiva Tiwari | DARKFLIX
# Backup: @allhty4ku
# Owner: @DarkVIPown

import logging

from bot import Bot


logger = logging.getLogger("DARKFLIX")


def main():
    try:
        logger.info("⚡ DARKFLIX BOT IS STARTING...")

        Bot().run()

    except KeyboardInterrupt:
        logger.info("DARKFLIX BOT STOPPED MANUALLY.")

    except Exception:
        logger.exception("DARKFLIX BOT STARTUP FAILED.")
        raise


if __name__ == "__main__":
    main()
