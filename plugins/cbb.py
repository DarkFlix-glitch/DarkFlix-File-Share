# (©) CodeXBotz | DarkFlix Edition (Shiva Tiwari | @DarkVIPown | @allhty4ku)

from pyrogram import __version__, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

from bot import Bot
from config import BRAND_OWNER, OWNER_HANDLE, BACKUP_CHANNEL, MOVIE_GROUP_URL


def _link(handle: str) -> str:
    return f"https://t.me/{handle.lstrip('@')}"


@Bot.on_callback_query(filters.regex(r"^(about|close)$"))
async def cb_handler(client: Bot, query: CallbackQuery):
    data = query.data
    await query.answer()

    if data == "about":
        await query.message.edit_text(
            text=(
                "⚡ <b>DarkFlix File Share</b>\n\n"
                f"👑 <b>Creator :</b> <a href='{_link(OWNER_HANDLE)}'>{BRAND_OWNER}</a>\n"
                f"📢 <b>Backup :</b> {BACKUP_CHANNEL}\n"
                f"🛠 <b>Owner :</b> {OWNER_HANDLE}\n"
                "🐍 <b>Language :</b> <code>Python3</code>\n"
                f"📚 <b>Library :</b> <a href='https://docs.pyrogram.org/'>Pyrogram {__version__}</a>\n\n"
                f"<i>© {BRAND_OWNER} • DarkFlix</i>"
            ),
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("👑 Owner", url=_link(OWNER_HANDLE)),
                        InlineKeyboardButton("📢 Backup", url=_link(BACKUP_CHANNEL)),
                    ],
                    [InlineKeyboardButton("🎬 Movie Group", url=MOVIE_GROUP_URL)],
                    [InlineKeyboardButton("🔒 Close", callback_data="close")],
                ]
            ),
        )

    elif data == "close":
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception:
            pass
