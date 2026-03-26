"""
配置管理模块 - 统一管理所有配置项
支持环境变量覆盖，适合生产/开发切换
"""
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMConfig:
    """LLM 提供商配置"""
    provider: str = os.getenv("LLM_PROVIDER", "openai")       # openai | deepseek | qwen | ollama | zhipu
    api_key: str = os.getenv("LLM_API_KEY", "")
    base_url: Optional[str] = os.getenv("LLM_BASE_URL", None)
    model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))
    max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))


@dataclass
class MarketConfig:
    """行情数据源配置"""
    # A 股数据源: akshare | tushare | baostock
    cn_provider: str = os.getenv("CN_MARKET_PROVIDER", "akshare")
    tushare_token: str = os.getenv("TUSHARE_TOKEN", "")

    # 美股/港股: yfinance | alphavantage | polygon
    us_hk_provider: str = os.getenv("US_HK_PROVIDER", "yfinance")
    alphavantage_key: str = os.getenv("ALPHAVANTAGE_KEY", "")
    polygon_key: str = os.getenv("POLYGON_KEY", "")

    # 数据缓存（秒）
    cache_ttl_realtime: int = int(os.getenv("CACHE_TTL_REALTIME", "60"))
    cache_ttl_daily: int = int(os.getenv("CACHE_TTL_DAILY", "3600"))


@dataclass
class IMConfig:
    """IM 适配器配置"""
    # 启用哪些 IM（逗号分隔）: telegram,wechat,feishu,slack,cli
    enabled: list = field(default_factory=lambda: os.getenv("IM_ENABLED", "cli").split(","))

    # Telegram
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_admin_ids: list = field(default_factory=lambda: [
        int(x) for x in os.getenv("TELEGRAM_ADMIN_IDS", "").split(",") if x.strip()
    ])

    # 飞书
    feishu_app_id: str = os.getenv("FEISHU_APP_ID", "")
    feishu_app_secret: str = os.getenv("FEISHU_APP_SECRET", "")
    feishu_verification_token: str = os.getenv("FEISHU_VERIFICATION_TOKEN", "")

    # Slack
    slack_bot_token: str = os.getenv("SLACK_BOT_TOKEN", "")
    slack_signing_secret: str = os.getenv("SLACK_SIGNING_SECRET", "")

    # 企业微信
    wxwork_corp_id: str = os.getenv("WXWORK_CORP_ID", "")
    wxwork_agent_id: str = os.getenv("WXWORK_AGENT_ID", "")
    wxwork_secret: str = os.getenv("WXWORK_SECRET", "")

    # Web hook 服务端口
    webhook_host: str = os.getenv("WEBHOOK_HOST", "0.0.0.0")
    webhook_port: int = int(os.getenv("WEBHOOK_PORT", "8080"))


@dataclass
class QuantConfig:
    """量化交易扩展配置"""
    enabled: bool = os.getenv("QUANT_ENABLED", "false").lower() == "true"
    broker: str = os.getenv("QUANT_BROKER", "backtrader")   # backtrader | vnpy | qmt
    data_dir: str = os.getenv("QUANT_DATA_DIR", "./data/quant")
    strategy_dir: str = os.getenv("QUANT_STRATEGY_DIR", "./strategies")


@dataclass
class AppConfig:
    """主配置"""
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    timezone: str = os.getenv("TIMEZONE", "Asia/Shanghai")

    llm: LLMConfig = field(default_factory=LLMConfig)
    market: MarketConfig = field(default_factory=MarketConfig)
    im: IMConfig = field(default_factory=IMConfig)
    quant: QuantConfig = field(default_factory=QuantConfig)


# 单例
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def reload_config() -> AppConfig:
    global _config
    _config = AppConfig()
    return _config
