"""
股票信息系统主入口
支持多 IM 并发运行，通过环境变量配置
"""
import asyncio
import logging
import sys
import os

# 将项目根目录添加到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_config
from core.market.router import create_router
from llm.manager import create_llm_manager
from im.engine import MessageEngine
from im.adapters import CLIAdapter, TelegramAdapter, FeishuAdapter, SlackAdapter

# ===== 日志配置 =====
def setup_logging(level: str = "INFO"):
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )
    # 屏蔽第三方库噪音
    for noisy in ("httpx", "httpcore", "telegram", "openai", "yfinance"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


async def build_adapters(engine: MessageEngine, config) -> list:
    """根据配置构建启用的 IM 适配器"""
    adapters = []
    enabled = [x.strip() for x in config.im.enabled if x.strip()]

    for im_name in enabled:
        try:
            if im_name == "cli":
                adapters.append(CLIAdapter(engine))

            elif im_name == "telegram":
                if not config.im.telegram_token:
                    logging.warning("Telegram: TELEGRAM_BOT_TOKEN 未配置，跳过")
                    continue
                adapters.append(TelegramAdapter(
                    engine=engine,
                    token=config.im.telegram_token,
                    admin_ids=config.im.telegram_admin_ids,
                ))

            elif im_name == "feishu":
                if not config.im.feishu_app_id:
                    logging.warning("飞书: FEISHU_APP_ID 未配置，跳过")
                    continue
                adapters.append(FeishuAdapter(
                    engine=engine,
                    app_id=config.im.feishu_app_id,
                    app_secret=config.im.feishu_app_secret,
                    verification_token=config.im.feishu_verification_token,
                    host=config.im.webhook_host,
                    port=config.im.webhook_port,
                ))

            elif im_name == "slack":
                if not config.im.slack_bot_token:
                    logging.warning("Slack: SLACK_BOT_TOKEN 未配置，跳过")
                    continue
                adapters.append(SlackAdapter(
                    engine=engine,
                    bot_token=config.im.slack_bot_token,
                    signing_secret=config.im.slack_signing_secret,
                    host=config.im.webhook_host,
                    port=config.im.webhook_port + 1,
                ))

            else:
                logging.warning(f"未知 IM 类型: {im_name}")

        except Exception as e:
            logging.error(f"初始化 {im_name} 失败: {e}")

    return adapters


async def main():
    config = get_config()
    setup_logging(config.log_level)
    logger = logging.getLogger("main")

    logger.info("=" * 50)
    logger.info("  📊 股票信息系统 启动中")
    logger.info("=" * 50)

    # 1. 初始化行情路由器
    logger.info("初始化行情数据层...")
    router = create_router(cache_ttl=config.market.cache_ttl_realtime)

    # 2. 初始化 LLM 管理器
    logger.info(f"初始化 LLM 层 (provider={config.llm.provider})...")
    llm_manager = create_llm_manager(config)

    # 3. 创建消息引擎
    engine = MessageEngine(router=router, llm_manager=llm_manager)

    # 4. 构建 IM 适配器
    adapters = await build_adapters(engine, config)
    if not adapters:
        logger.error("没有可用的 IM 适配器，退出。请检查 IM_ENABLED 配置。")
        return

    logger.info(f"已启用 IM 适配器: {[a.name for a in adapters]}")

    # 5. 并发启动所有适配器
    tasks = [asyncio.create_task(adapter.start()) for adapter in adapters]
    try:
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在停止...")
    finally:
        for adapter in adapters:
            await adapter.stop()
        logger.info("系统已安全停止。")


if __name__ == "__main__":
    asyncio.run(main())
