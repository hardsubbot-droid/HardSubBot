import asyncio
import logging
from config import BOT_TOKEN, validate_config
from telegram.ext import Application
from assistant.session_manager import AssistantSessionManager
from bot.handlers import register_handlers
from core.task_manager import TaskManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hardsubbot")

async def post_init(application):
    assistant = application.bot_data["assistant"]
    await assistant.connect_if_authorized()
    await application.bot_data["task_manager"].start()
    try:
        me = await application.bot.get_me()
        log.info("Bot started: @%s (polling)", me.username)
        if assistant.client:
            await assistant.verify_group_access(__import__("config").GROUP_ID)
    except Exception:
        log.warning("Startup group check did not pass; verify bot and assistant membership/permissions", exc_info=True)

async def post_shutdown(application):
    await application.bot_data["task_manager"].stop()
    await application.bot_data["assistant"].disconnect()

async def run():
    issues = validate_config()
    if issues:
        raise SystemExit("Configuration error: " + "; ".join(issues))
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).post_shutdown(post_shutdown).build()
    app.bot_data["assistant"] = AssistantSessionManager()
    app.bot_data["task_manager"] = TaskManager(app)
    register_handlers(app)
    log.info("Starting HardSubBot with Telegram polling")
    await app.run_polling(allowed_updates=__import__("telegram").Update.ALL_TYPES)

if __name__ == "__main__":
    asyncio.run(run())
