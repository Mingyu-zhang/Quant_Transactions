"""
Telegram Bot 适配器
依赖: pip install python-telegram-bot
"""
import logging
from typing import Optional

from ..base import BaseIMAdapter
from ..engine import MessageEngine

logger = logging.getLogger(__name__)


class TelegramAdapter(BaseIMAdapter):
    """Telegram Bot 适配器"""

    def __init__(self, engine: MessageEngine, token: str, admin_ids: list = None):
        super().__init__(engine)
        self._token = token
        self._admin_ids = set(admin_ids or [])
        self._app = None

    @property
    def name(self) -> str:
        return "telegram"

    async def start(self):
        try:
            from telegram import Update
            from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
        except ImportError:
            raise ImportError("请安装 python-telegram-bot: pip install python-telegram-bot")

        app = Application.builder().token(self._token).build()

        async def start_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
            await update.message.reply_text(
                "欢迎使用股票助手！📊\n发送 `帮助` 查看可用指令。",
                parse_mode="Markdown",
            )

        async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
            if not update.message or not update.message.text:
                return
            user_id = str(update.effective_user.id)

            # 权限检查
            if self._admin_ids and int(user_id) not in self._admin_ids:
                await update.message.reply_text("⛔ 您无权使用此 Bot。")
                return

            text = update.message.text
            try:
                await update.message.reply_text("⏳ 查询中...", parse_mode="Markdown")
                response = await self._engine.process(text, user_id=f"tg_{user_id}")
                # Telegram 消息长度限制 4096
                if len(response) > 4000:
                    for i in range(0, len(response), 4000):
                        await update.message.reply_text(
                            response[i:i+4000], parse_mode="Markdown"
                        )
                else:
                    await update.message.reply_text(response, parse_mode="Markdown")
            except Exception as e:
                logger.error(f"Telegram 处理消息失败: {e}")
                await update.message.reply_text(f"❌ 处理失败: {str(e)[:200]}")

        app.add_handler(CommandHandler("start", start_cmd))
        app.add_handler(CommandHandler("help", lambda u, c: handle_message(u, c)))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

        self._app = app
        logger.info("Telegram Bot 启动中...")
        await app.initialize()
        await app.start()
        await app.updater.start_polling()
        logger.info("Telegram Bot 已启动，等待消息...")
        # 保持运行
        await app.updater.idle()

    async def stop(self):
        if self._app:
            await self._app.stop()
            await self._app.shutdown()
            logger.info("Telegram Bot 已停止")
