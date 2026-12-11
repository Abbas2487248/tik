import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

from downloader import download_tiktok

BOT_TOKEN = os.getenv("BOT_TOKEN")
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "49"))
MAX_CONCURRENT_DOWNLOADS = int(os.getenv("MAX_CONCURRENT_DOWNLOADS", "2"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("tiktok-bot")
download_slots = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
ALLOWED_HOSTS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}


def is_tiktok_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
        return host in ALLOWED_HOSTS or host.endswith(".tiktok.com")
    except Exception:
        return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في بوت تنزيل TikTok 🎬\n\n"
        "أرسل رابط فيديو TikTok عام وسأحاول تنزيله وإرساله هنا.\n"
        "ملاحظة: قد لا تعمل بعض الروابط الخاصة أو المحمية."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "طريقة الاستخدام:\n"
        "1) انسخ رابط فيديو TikTok.\n"
        "2) أرسله إلى هذه المحادثة.\n"
        "3) انتظر حتى يكتمل التنزيل والإرسال.\n\n"
        "استخدم فقط الفيديوهات التي تملك حق تنزيلها أو إعادة مشاركتها."
    )


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    match = URL_RE.search(message.text or "")
    if not match:
        await message.reply_text("أرسل رابط فيديو TikTok صحيحاً.")
        return

    url = match.group(0).rstrip(".,،!?)]}")
    if not is_tiktok_url(url):
        await message.reply_text("هذا لا يبدو رابط TikTok. أرسل رابطاً يبدأ بـ tiktok.com.")
        return

    status = await message.reply_text("⏳ جارٍ فحص الرابط وتنزيل الفيديو...")
    async with download_slots:
        try:
            await context.bot.send_chat_action(
                chat_id=message.chat_id, action=ChatAction.UPLOAD_VIDEO
            )
            with tempfile.TemporaryDirectory(prefix="tiktok_") as temp_dir:
                video_path = await asyncio.to_thread(download_tiktok, url, temp_dir)
                size_mb = Path(video_path).stat().st_size / (1024 * 1024)

                if size_mb > MAX_FILE_MB:
                    await status.edit_text(
                        f"تعذر الإرسال: حجم الفيديو {size_mb:.1f} MB، "
                        f"والحد المضبوط هو {MAX_FILE_MB} MB."
                    )
                    return

                await status.edit_text("✅ اكتمل التنزيل. جارٍ إرسال الفيديو...")
                with open(video_path, "rb") as video:
                    await message.reply_video(
                        video=video,
                        supports_streaming=True,
                        read_timeout=120,
                        write_timeout=120,
                        caption="تم التنزيل بواسطة بوت TikTok 🎬",
                    )
                await status.delete()
        except Exception as exc:
            log.exception("Download failed")
            error_text = str(exc)
            if len(error_text) > 500:
                error_text = error_text[:500] + "..."
            await status.edit_text(
                "❌ لم أتمكن من تنزيل هذا الفيديو.\n"
                "قد يكون الرابط خاصاً أو غير متاح أو أن TikTok غيّر طريقة الوصول.\n"
                f"التفاصيل: {error_text}"
            )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing. Add it to GitHub Secrets.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    log.info("Bot started. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
