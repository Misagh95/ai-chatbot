"""
AI Chatbot for Telegram
Simple AI chat using OpenRouter or Aerolink-compatible API.
"""
import os
import logging
from typing import Any, Optional

import httpx
from dotenv import load_dotenv
from telegram import Update, BotCommand
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "")
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "openai/gpt-3.5-turbo")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are a helpful assistant.")

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def is_admin(chat_id: Any) -> bool:
    if not ADMIN_CHAT_ID:
        return True
    return str(chat_id) in ADMIN_CHAT_ID.split(",")


async def ask_ai(text: str) -> Optional[str]:
    if not AI_API_KEY:
        return None
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{AI_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {AI_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": AI_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": text},
                    ],
                    "temperature": 0.7,
                },
            )
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"].strip()
            logger.warning(f"AI API error {r.status_code}: {r.text[:200]}")
    except Exception as e:
        logger.warning(f"AI failed: {e}")
    return None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message:
        return
    await update.message.reply_text(
        "🤖 AI Chatbot\n\n"
        "Send me any message and I will reply using AI.\n\n"
        "/setprompt <text> - Set system prompt\n"
        "/status - Show status"
    )


async def cmd_setprompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message:
        return
    if not is_admin(update.effective_chat.id):
        return
    if not context.args:
        await update.message.reply_text("❌ Usage: /setprompt <text>")
        return
    global SYSTEM_PROMPT
    SYSTEM_PROMPT = " ".join(context.args)
    await update.message.reply_text("✅ System prompt updated.")


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message:
        return
    status = "Configured" if AI_API_KEY else "Missing AI_API_KEY"
    await update.message.reply_text(f"🤖 AI: {status}\nModel: {AI_MODEL}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message or not update.message.text:
        return
    if update.message.text.startswith("/"):
        return
    wait = await update.message.reply_text("🤖 Thinking...")
    answer = await ask_ai(update.message.text)
    if not answer:
        await wait.edit_text("❌ AI not available. Check AI_API_KEY.")
        return
    await wait.delete()
    await update.message.reply_text(answer[:4096])


async def post_init(application: Application) -> None:
    commands = [BotCommand("start", "Start"), BotCommand("setprompt", "Set prompt"), BotCommand("status", "Status")]
    await application.bot.set_my_commands(commands)


def main() -> None:
    if not TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN missing!")
        return
    application = Application.builder().token(TOKEN).post_init(post_init).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("setprompt", cmd_setprompt))
    application.add_handler(CommandHandler("status", cmd_status))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()


if __name__ == "__main__":
    main()
