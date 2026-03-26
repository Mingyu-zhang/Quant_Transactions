"""
股票数据模型 - 统一的数据结构定义
所有市场的数据均转换为这些标准模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
from enum import Enum


class Market(str, Enum):
    CN = "CN"        # A 股
    HK = "HK"        # 港股
    US = "US"        # 美股


class StockStatus(str, Enum):
    NORMAL = "normal"
    SUSPENDED = "suspended"
    DELISTED = "delisted"


@dataclass
class StockInfo:
    """股票基本信息"""
    symbol: str                     # 标准化代码，如 600519.SH / 0700.HK / AAPL
    name: str
    market: Market
    currency: str
    sector: str = ""
    industry: str = ""
    status: StockStatus = StockStatus.NORMAL
    list_date: Optional[str] = None
    extra: dict = field(default_factory=dict)


@dataclass
class Quote:
    """实时行情"""
    symbol: str
    name: str
    market: Market
    price: float
    change: float           # 涨跌额
    change_pct: float       # 涨跌幅 %
    open: float
    high: float
    low: float
    prev_close: float
    volume: float           # 成交量（股）
    turnover: float         # 成交额（原币种）
    currency: str
    timestamp: datetime
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    market_cap: Optional[float] = None
    extra: dict = field(default_factory=dict)

    @property
    def change_emoji(self) -> str:
        if self.change_pct > 0:
            return "🔴"   # 中国惯例：涨红
        elif self.change_pct < 0:
            return "🟢"   # 跌绿
        return "⚪"

    def to_brief(self) -> str:
        sign = "+" if self.change >= 0 else ""
        return (
            f"{self.change_emoji} **{self.name}** ({self.symbol})\n"
            f"价格: {self.price:.2f} {self.currency}  "
            f"涨跌: {sign}{self.change:.2f} ({sign}{self.change_pct:.2f}%)\n"
            f"开/高/低: {self.open:.2f} / {self.high:.2f} / {self.low:.2f}\n"
            f"成交量: {self.volume:,.0f}  成交额: {self.turnover:,.0f}\n"
            f"更新: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
        )


@dataclass
class HistoricalBar:
    """K 线数据"""
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float = 0.0
    adj_factor: float = 1.0     # 复权因子


@dataclass
class FinancialIndicator:
    """财务指标"""
    symbol: str
    report_date: str
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    eps: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    gross_margin: Optional[float] = None
    debt_ratio: Optional[float] = None


@dataclass
class NewsItem:
    """新闻/公告"""
    title: str
    url: str
    source: str
    published_at: datetime
    summary: str = ""
    sentiment: Optional[float] = None   # -1 ~ +1，由 LLM 分析填充


@dataclass
class MarketIndex:
    """指数行情"""
    symbol: str
    name: str
    price: float
    change_pct: float
    timestamp: datetime
