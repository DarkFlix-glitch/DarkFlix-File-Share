# (©)Shiva Tiwari | DarkFlix

from aiohttp import web
from plugins import web_server

import pyromod.listen
from pyrogram import Client
from pyrogram.enums import ChatMemberStatus, ParseMode
import sys
from datetime import datetime

from config import API_HASH, APP_ID, LOGGER, TG_BOT_TOKEN, TG_BOT_WORKERS, CHANNEL_ID, PORT
from database.database import get_fsub_list


ascii_art = """
██████╗░░█████╗░██████╗░██╗░░██╗███████╗██╗░░░░░██╗██╗░░██╗
██╔══██╗██╔══██╗██╔══██╗██║░██╔╝██╔════╝██║░░░░░██║╚██╗██╔╝
██║░░██║███████║██████╔╝█████╔╝░█████╗░░██║░░░░░██║░╚███╔╝░
██║░░██║██╔══██║██╔══██╗██╔═██╗░██╔══╝░░██║░░░░░██║░██╔██╗░
██████╔╝██║░░██║██║░░██║██║░░██╗██║░░░░░███████╗██║██╔╝░██╗
╚═════╝░╚═╝░░╚═╝╚═╝░░╚═╝╚═╝░░╚═╝╚═╝░░░░░╚══════╝╚═╝╚═╝░░╚═╝
"""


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
        self._web_runner = None

    async def start(self):
        await super().start()
        usr_bot_me = await self.get_me()
        self.uptime = datetime.now()
        self.username = usr_bot_me.username

        # ---------------- DB CHANNEL (zaroori: fail hua to bot band) ----------------
        try:
            db_channel = await self.get_chat(CHANNEL_ID)
            self.db_channel = db_channel
            test = await self.send_message(chat_id=db_channel.id, text="Test Message")
            await test.delete()
        except Exception as e:
            self.LOGGER(__name__).warning(e)
            self.LOGGER(__name__).warning(
                f"Make Sure bot is Admin in DB Channel, and Double check the CHANNEL_ID Value, Current Value {CHANNEL_ID}"
            )
            self.LOGGER(__name__).info("\nBot Stopped. Contact https://t.me/DarkVIPown for DarkFlix support")
            sys.exit(1)

        # ---------------- FORCE SUB CHANNELS (DB se, sirf warning) ----------------
        # Ek channel me dikkat ho to bot band nahi hoga; sudo /fsublist se check kar sakta hai.
        try:
            for ch in await get_fsub_list():
                try:
                    chat = await self.get_chat(ch)
                    me = await self.get_chat_member(ch, "me")
                    if me.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                        self.LOGGER(__name__).info(f"Force Sub OK: {chat.title} ({ch})")
                    else:
                        self.LOGGER(__name__).warning(f"Bot is NOT admin in Force Sub channel: {chat.title} ({ch})")
                except Exception as e:
                    self.LOGGER(__name__).warning(
                        f"Force Sub channel {ch} check failed (bot admin hai ya ID sahi hai?): {e}"
                    )
        except Exception as e:
            self.LOGGER(__name__).warning(f"Force Sub list could not be loaded: {e}")

        # ---------------- Premium expiry reminders ----------------
        try:
            from plugins.start import ensure_expiry_task
            ensure_expiry_task(self)
        except Exception as e:
            self.LOGGER(__name__).warning(f"Premium expiry task not started: {e}")

        self.LOGGER(__name__).info("Bot Running..!\n\nCreated by Shiva Tiwari (DarkFlix)\nhttps://t.me/DarkVIPown")
        print(ascii_art)
        print("""Welcome to DarkFlix File Sharing Bot — Managed by Shiva Tiwari""")

        # web-response
        try:
            port_num = int(PORT)
        except (TypeError, ValueError):
            self.LOGGER(__name__).warning(f"Invalid PORT value {PORT!r}, falling back to 8080")
            port_num = 8080

        app = web.AppRunner(await web_server())
        await app.setup()
        self._web_runner = app
        bind_address = "0.0.0.0"
        await web.TCPSite(app, bind_address, port_num).start()

    async def stop(self, *args, **kwargs):
        if self._web_runner is not None:
            try:
                await self._web_runner.cleanup()
            except Exception as e:
                self.LOGGER(__name__).warning(f"Web runner cleanup warning: {e}")
            finally:
                self._web_runner = None
        await super().stop()
        self.LOGGER(__name__).info("Bot stopped.")
