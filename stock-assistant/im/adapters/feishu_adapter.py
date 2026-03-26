"""
飞书 Lark Bot 适配器
通过 Webhook 接收消息，支持事件回调
依赖: pip install lark-oapi
"""
import asyncio
import hashlib
import hmac
import json
import logging
import time
from aiohttp import web

from ..base import BaseIMAdapter
from ..engine import MessageEngine

logger = logging.getLogger(__name__)


class FeishuAdapter(BaseIMAdapter):
    """飞书机器人适配器"""

    def __init__(
        self,
        engine: MessageEngine,
        app_id: str,
        app_secret: str,
        verification_token: str = "",
        host: str = "0.0.0.0",
        port: int = 8080,
    ):
        super().__init__(engine)
        self._app_id = app_id
        self._app_secret = app_secret
        self._verification_token = verification_token
        self._host = host
        self._port = port
        self._web_app: web.Application = None
        self._runner: web.AppRunner = None
        self._access_token: str = ""
        self._token_expire: float = 0

    @property
    def name(self) -> str:
        return "feishu"

    async def _get_access_token(self) -> str:
        if self._access_token and time.time() < self._token_expire:
            return self._access_token
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                resp = await session.post(
                    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                    json={"app_id": self._app_id, "app_secret": self._app_secret},
                )
                data = await resp.json()
                self._access_token = data["tenant_access_token"]
                self._token_expire = time.time() + data["expire"] - 60
                return self._access_token
        except Exception as e:
            logger.error(f"获取飞书 access_token 失败: {e}")
            return ""

    async def _send_message(self, open_id: str, text: str):
        token = await self._get_access_token()
        if not token:
            return
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                await session.post(
                    "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id",
                    headers={"Authorization": f"Bearer {token}"},
                    json={
                        "receive_id": open_id,
                        "msg_type": "text",
                        "content": json.dumps({"text": text}),
                    },
                )
        except Exception as e:
            logger.error(f"飞书发消息失败: {e}")

    async def _handle_webhook(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            return web.Response(status=400, text="Bad JSON")

        # 验证 token
        if self._verification_token:
            if body.get("token") != self._verification_token:
                return web.Response(status=401, text="Unauthorized")

        # URL 验证挑战
        if body.get("type") == "url_verification":
            return web.json_response({"challenge": body.get("challenge", "")})

        # 处理消息事件
        event_type = body.get("header", {}).get("event_type", "")
        if event_type == "im.message.receive_v1":
            event = body.get("event", {})
            msg = event.get("message", {})
            sender = event.get("sender", {})
            open_id = sender.get("sender_id", {}).get("open_id", "")
            user_id = f"feishu_{open_id}"

            # 提取文本
            content = json.loads(msg.get("content", "{}"))
            text = content.get("text", "").strip()

            if text:
                asyncio.create_task(self._process_and_reply(text, user_id, open_id))

        return web.json_response({"code": 0})

    async def _process_and_reply(self, text: str, user_id: str, open_id: str):
        try:
            response = await self._engine.process(text, user_id=user_id)
            await self._send_message(open_id, response)
        except Exception as e:
            logger.error(f"飞书处理消息失败: {e}")
            await self._send_message(open_id, f"❌ 处理失败: {str(e)[:200]}")

    async def start(self):
        self._web_app = web.Application()
        self._web_app.router.add_post("/webhook/feishu", self._handle_webhook)
        self._runner = web.AppRunner(self._web_app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self._host, self._port)
        await site.start()
        logger.info(f"飞书 Webhook 监听: http://{self._host}:{self._port}/webhook/feishu")

    async def stop(self):
        if self._runner:
            await self._runner.cleanup()
            logger.info("飞书适配器已停止")
