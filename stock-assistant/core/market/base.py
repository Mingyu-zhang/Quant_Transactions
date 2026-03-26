"""
股票数据提供商抽象基类
所有市场适配器都必须继承此类并实现接口
"""
from abc import ABC, abstractmethod
from typing import List, Optional
from ..models import Quote, HistoricalBar, StockInfo, NewsItem, MarketIndex


class BaseMarketProvider(ABC):
    """行情数据提供商抽象接口"""

    @abstractmethod
    async def get_quote(self, symbol: str) -> Optional[Quote]:
        """获取实时行情"""
        ...

    @abstractmethod
    async def get_history(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        period: str = "daily",  # daily | weekly | monthly
        adjust: str = "qfq",    # qfq 前复权 | hfq 后复权 | none
    ) -> List[HistoricalBar]:
        """获取历史 K 线"""
        ...

    @abstractmethod
    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        ...

    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        """搜索股票（可选实现）"""
        return []

    async def get_news(self, symbol: str, limit: int = 10) -> List[NewsItem]:
        """获取相关新闻（可选实现）"""
        return []

    async def get_index_quotes(self) -> List[MarketIndex]:
        """获取主要指数行情（可选实现）"""
        return []
