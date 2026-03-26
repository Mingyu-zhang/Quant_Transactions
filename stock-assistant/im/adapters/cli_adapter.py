"""
命令行交互适配器（开发/调试首选）
支持多行输入、颜色输出
"""
import asyncio
import logging
import sys

from ..base import BaseIMAdapter
from ..engine import MessageEngine

logger = logging.getLogger(__name__)


class CLIAdapter(BaseIMAdapter):
    """命令行交互适配器"""

    def __init__(self, engine: MessageEngine):
        super().__init__(engine)
        self._running = False

    @property
    def name(self) -> str:
        return "cli"

    async def start(self):
        self._running = True
        print("\n" + "=" * 60)
        print("  📊 股票信息助手  —  CLI 模式")
        print("  输入 `帮助` 查看指令，Ctrl+C 退出")
        print("=" * 60 + "\n")

        while self._running:
            try:
                user_input = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input("你: ").strip()
                )
                if not user_input:
                    continue
                if user_input.lower() in ("exit", "quit", "bye", "退出"):
                    print("再见！👋")
                    break

                print("助手: 思考中...\r", end="", flush=True)
                response = await self._engine.process(user_input, user_id="cli_user")
                # 清除"思考中"
                print(" " * 20 + "\r", end="")
                print(f"助手:\n{response}\n")

            except KeyboardInterrupt:
                print("\n再见！👋")
                break
            except EOFError:
                break
            except Exception as e:
                print(f"助手: ❌ 发生错误: {e}\n")
                logger.error(f"CLI 处理失败: {e}", exc_info=True)

    async def stop(self):
        self._running = False
