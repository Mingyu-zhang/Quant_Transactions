"""
Slack Bot 适配器
依赖: pip install slack-bolt aiohttp
"""
import asyncio
import logging
from aiohttp import web

from ..base import BaseIMAdapter
from ..engine import MessageEngine

logger = logging.getLogger(__name__)


class SlackAdapter(BaseIMAdapter):
    """Slack Bot 适配器"""

    def __init__(
        self,
        engine: MessageEngine,
        bot_token: str,
        signing_secret: str,
        host: str = "0.0.0.0",
        port: int = 8081,
    ):
        super().__init__(engine)
        self._bot_token = bot_token
        self._signing_secret = signing_secret
        self._host = host
        self._port = port

    @property
    def name(self) -> str:
        return "slack"

    async def start(self):
        try:
            from slack_bolt.async_app import AsyncApp
            from slack_bolt.adapter.aiohttp import AsyncSlackRequestHandler
        except ImportError:
            raise ImportError("请安装: pip install slack-bolt aiohttp")

        slack_app = AsyncApp(token=self._bot_token, signing_secret=self._signing_secret)

        @slack_app.event("message")
        async def handle_message(event, say):
            if event.get("bot_id"):
                return
            user_id = f"slack_{event.get('user', 'unknown')}"
            text = event.get("text", "").strip()
            if not text:
                return
            try:
                response = await self._engine.process(text, user_id=user_id)
                await say(response)
            except Exception as e:
                logger.error(f"Slack 处理消息失败: {e}")
                await say(f"❌ 处理失败: {str(e)[:200]}")

        handler = AsyncSlackRequestHandler(slack_app)

        web_app = web.Application()
        async def slack_events(request):
            return await handler.handle(request)

        web_app.router.add_post("/slack/events", slack_events)
        runner = web.AppRunner(web_app)
        await runner.setup()
        site = web.TCPSite(runner, self._host, self._port)
        await site.start()
        logger.info(f"Slack Webhook 监听: http://{self._host}:{self._port}/slack/events")

    async def stop(self):
        logger.info("Slack 适配器已停止")
