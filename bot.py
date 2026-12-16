
# (©) Shiva Tiwari | DarkFlix Edition
# Backup: @allhty4ku | Owner: @DarkVIPown

import logging
import inspect

from aiohttp import web
from plugins import web_server

import pyromod.listen

from pyrogram import Client
from pyrogram.enums import ChatMemberStatus, ParseMode

from datetime import datetime

from config import (
    API_HASH,
    APP_ID,
    LOGGER,
    TG_BOT_TOKEN,
    TG_BOT_WORKERS,
    CHANNEL_ID,
    PORT,
)

from database.database import get_fsub_list


# =====================================================================================##
# DARKFLIX LOGO
# =====================================================================================##

ascii_art = """
██████╗░░█████╗░██████╗░██╗░░██╗███████╗██╗░░░░░██╗██╗░░██╗
██╔══██╗██╔══██╗██╔══██╗██║░██╔╝██╔════╝██║░░░░░██║╚██╗██╔╝
██║░░██║███████║██████╔╝█████╔╝░█████╗░░██║░░░░░██║░╚███╔╝░
██║░░██║██╔══██║██╔══██╗██╔═██╗░██╔══╝░░██║░░░░░██║░██╔██╗░
██████╔╝██║░░██║██║░░██║██║░░██╗██║░░░░░███████╗██║██╔╝░██╗
╚═════╝░╚═╝░░╚═╝╚═╝░░╚═╝╚═╝░░╚═╝╚═╝░░░░░╚══════╝╚═╝╚═╝░░╚═╝
"""


# =====================================================================================##
# BOT CLASS
# =====================================================================================##

class Bot(Client):

    def __init__(self):

        super().__init__(
            name="Bot",
            api_hash=API_HASH,
            api_id=APP_ID,
            plugins={
                "root": "plugins"
            },
            workers=TG_BOT_WORKERS,
            bot_token=TG_BOT_TOKEN,
            parse_mode=ParseMode.HTML,
        )

        self.LOGGER = LOGGER

        self.invitelink = None
        self.db_channel = None
        self.username = None
        self.uptime = None

        self._web_runner = None
        self._web_site = None

    # =================================================================================##
    # BOT START
    # =================================================================================##

    async def start(self):

        await super().start()

        try:

            # --------------------------------------------------------------------------
            # BOT INFORMATION
            # --------------------------------------------------------------------------

            usr_bot_me = await self.get_me()

            self.uptime = datetime.now()
            self.username = usr_bot_me.username

            self.LOGGER(__name__).info(
                f"DarkFlix Bot Connected: @{self.username}"
            )

            # --------------------------------------------------------------------------
            # DATABASE CHANNEL CHECK
            # --------------------------------------------------------------------------

            try:

                db_channel = await self.get_chat(CHANNEL_ID)

                self.db_channel = db_channel

                test = await self.send_message(
                    chat_id=db_channel.id,
                    text="Test Message",
                )

                await test.delete()

                self.LOGGER(__name__).info(
                    f"Database Channel Connected: {db_channel.title}"
                )

            except Exception as e:

                self.LOGGER(__name__).exception(
                    f"Database Channel Error: {e}"
                )

                raise RuntimeError(
                    "DarkFlix Database Channel check failed. "
                    "Check CHANNEL_ID and bot admin permissions."
                ) from e

            # --------------------------------------------------------------------------
            # FORCE SUB CHANNEL CHECK
            # --------------------------------------------------------------------------

            try:

                fsub_channels = await get_fsub_list()

                for ch in (fsub_channels or []):

                    try:

                        chat = await self.get_chat(ch)

                        me = await self.get_chat_member(
                            chat_id=chat.id,
                            user_id=usr_bot_me.id,
                        )

                        if me.status in (
                            ChatMemberStatus.ADMINISTRATOR,
                            ChatMemberStatus.OWNER,
                        ):

                            self.LOGGER(__name__).info(
                                f"Force Sub OK: {chat.title} ({chat.id})"
                            )

                        else:

                            self.LOGGER(__name__).warning(
                                f"Bot is NOT admin in Force Sub channel: "
                                f"{chat.title} ({chat.id})"
                            )

                    except Exception as e:

                        self.LOGGER(__name__).warning(
                            f"Force Sub channel {ch} check failed: {e}"
                        )

            except Exception as e:

                self.LOGGER(__name__).warning(
                    f"Force Sub list could not be loaded: {e}"
                )

            # --------------------------------------------------------------------------
            # PREMIUM EXPIRY REMINDERS
            # --------------------------------------------------------------------------

            try:

                from plugins.start import ensure_expiry_task

                result = ensure_expiry_task(self)

                # Await coroutine if the function is asynchronous.
                # Do not await an already-created background Task.

                if inspect.iscoroutine(result):
                    await result

                self.LOGGER(__name__).info(
                    "Premium expiry task initialized."
                )

            except Exception as e:

                self.LOGGER(__name__).warning(
                    f"Premium expiry task not started: {e}"
                )

            # --------------------------------------------------------------------------
            # BOT STARTUP MESSAGE
            # --------------------------------------------------------------------------

            self.LOGGER(__name__).info(
                "Bot Running..!\n\n"
                "Created by Shiva Tiwari (DarkFlix)\n"
                "https://t.me/DarkVIPown"
            )

            print(ascii_art)

            print(
                "Welcome to DarkFlix File Sharing Bot — "
                "Managed by Shiva Tiwari"
            )

            # --------------------------------------------------------------------------
            # WEB SERVER CONFIGURATION
            # --------------------------------------------------------------------------

            try:

                port_num = int(PORT)

                if not 1 <= port_num <= 65535:
                    raise ValueError("Port out of range")

            except (TypeError, ValueError) as e:

                self.LOGGER(__name__).warning(
                    f"Invalid PORT {PORT!r}: {e}. Falling back to 8080."
                )

                port_num = 8080

            # --------------------------------------------------------------------------
            # WEB SERVER START
            # --------------------------------------------------------------------------

            runner = web.AppRunner(
                await web_server()
            )

            self._web_runner = runner

            try:

                await runner.setup()

                self._web_site = web.TCPSite(
                    runner,
                    "0.0.0.0",
                    port_num,
                )

                await self._web_site.start()

                self.LOGGER(__name__).info(
                    f"DarkFlix Web Server Running on port {port_num}"
                )

            except Exception:

                await runner.cleanup()

                self._web_runner = None
                self._web_site = None

                raise

        except Exception:

            self.LOGGER(__name__).exception(
                "DarkFlix Bot startup failed."
            )

            # Clean up partially initialized web server

            if self._web_runner is not None:

                try:
                    await self._web_runner.cleanup()

                except Exception:
                    pass

                self._web_runner = None
                self._web_site = None

            # Stop partially started Pyrogram client

            try:
                await super().stop()

            except Exception:
                pass

            raise

    # =================================================================================##
    # BOT STOP
    # =================================================================================##

    async def stop(self, *args, **kwargs):

        try:

            if self._web_runner is not None:

                try:

                    await self._web_runner.cleanup()

                    self.LOGGER(__name__).info(
                        "DarkFlix Web Server Stopped."
                    )

                except Exception as e:

                    self.LOGGER(__name__).warning(
                        f"Web runner cleanup warning: {e}"
                    )

                finally:

                    self._web_runner = None
                    self._web_site = None

        finally:

            await super().stop(*args, **kwargs)

            self.LOGGER(__name__).info(
                "DarkFlix Bot stopped."
            )


# =====================================================================================##
# DARKFLIX BOT READY
# =====================================================================================##
