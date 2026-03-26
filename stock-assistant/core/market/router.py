"""
行情数据路由层
根据代码格式自动识别市场，并路由到对应提供商
支持缓存以减少 API 调用
"""
import asyncio
import logging
import time
from typing import Dict, List, Optional, Tuple

from ..models import Quote, HistoricalBar, StockInfo, Market, MarketIndex
from .base import BaseMarketProvider
from .cn_provider import AkShareProvider
from .us_hk_provider import YFinanceProvider

logger = logging.getLogger(__name__)

# 简单内存缓存
_quote_cache: Dict[str, Tuple[Quote, float]] = {}
_CACHE_TTL = 60  # 秒


def _infer_market(symbol: str) -> Market:
    """根据代码格式推断市场"""
    s = symbol.upper().strip()
    # A 股
    if any(s.startswith(p) for p in ("6", "0", "3", "SH", "SZ", "BJ")) or s.endswith((".SH", ".SZ", ".BJ")):
        return Market.CN
    # 港股
    if s.endswith(".HK") or (s.isdigit() and 1 <= len(s) <= 5):
        return Market.HK
    # 默认美股
    return Market.US


class MarketRouter:
    """行情数据统一路由器"""

    def __init__(self, cache_ttl: int = 60):
        self._providers: Dict[Market, BaseMarketProvider] = {}
        self._cache_ttl = cache_ttl
        self._cache: Dict[str, Tuple[object, float]] = {}

    def register(self, market: Market, provider: BaseMarketProvider):
        """注册数据提供商"""
        self._providers[market] = provider
        logger.info(f"注册数据提供商: {market.value} -> {type(provider).__name__}")

    def _get_provider(self, market: Market) -> Optional[BaseMarketProvider]:
        return self._providers.get(market)

    def _cache_get(self, key: str) -> Optional[object]:
        entry = self._cache.get(key)
        if entry and (time.time() - entry[1]) < self._cache_ttl:
            return entry[0]
        return None

    def _cache_set(self, key: str, value: object):
        self._cache[key] = (value, time.time())

    async def get_quote(self, symbol: str) -> Optional[Quote]:
        cache_key = f"quote:{symbol}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        market = _infer_market(symbol)
        provider = self._get_provider(market)
        if not provider:
            logger.error(f"没有可用的数据提供商: {market.value}")
            return None

        quote = await provider.get_quote(symbol)
        if quote:
            self._cache_set(cache_key, quote)
        return quote

    async def get_quotes_batch(self, symbols: List[str]) -> Dict[str, Optional[Quote]]:
        """并发批量获取行情"""
        tasks = {sym: self.get_quote(sym) for sym in symbols}
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        return {
            sym: (res if not isinstance(res, Exception) else None)
            for sym, res in zip(tasks.keys(), results)
        }

    async def get_history(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        period: str = "daily",
        adjust: str = "qfq",
    ) -> List[HistoricalBar]:
        market = _infer_market(symbol)
        provider = self._get_provider(market)
        if not provider:
            return []
        return await provider.get_history(symbol, start_date, end_date, period, adjust)

    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        cache_key = f"info:{symbol}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        market = _infer_market(symbol)
        provider = self._get_provider(market)
        if not provider:
            return None

        info = await provider.get_stock_info(symbol)
        if info:
            self._cache_set(cache_key, info)
        return info

    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        """跨市场搜索股票"""
        tasks = []
        for provider in self._providers.values():
            tasks.append(provider.search_stocks(keyword))
        results_list = await asyncio.gather(*tasks, return_exceptions=True)
        results = []
        for r in results_list:
            if isinstance(r, list):
                results.extend(r)
        return results

    async def get_all_indices(self) -> List[MarketIndex]:
        """获取所有市场主要指数"""
        tasks = [p.get_index_quotes() for p in self._providers.values()]
        results_list = await asyncio.gather(*tasks, return_exceptions=True)
        results = []
        for r in results_list:
            if isinstance(r, list):
                results.extend(r)
        return results


# ===== 工厂函数 =====
def create_router(cache_ttl: int = 60) -> MarketRouter:
    """创建并初始化路由器（懒加载提供商）"""
    router = MarketRouter(cache_ttl=cache_ttl)

    errors = []
    try:
        cn_provider = AkShareProvider()
        router.register(Market.CN, cn_provider)
    except Exception as e:
        errors.append(f"A 股提供商初始化失败: {e}")

    try:
        us_hk_provider = YFinanceProvider()
        router.register(Market.US, us_hk_provider)
        router.register(Market.HK, us_hk_provider)
    except Exception as e:
        errors.append(f"美股/港股提供商初始化失败: {e}")

    if errors:
        for err in errors:
            logger.warning(err)

    return router


# 全局单例（懒初始化）
_router: Optional[MarketRouter] = None

def get_router() -> MarketRouter:
    global _router
    if _router is None:
        _router = create_router()
    return _router
