"""
美股 & 港股数据提供商
基于 yfinance（免费，无需 API key）
可扩展接入 Polygon / Alpha Vantage
"""
import asyncio
import logging
from datetime import datetime
from typing import List, Optional

from ..models import Quote, HistoricalBar, StockInfo, Market, MarketIndex
from .base import BaseMarketProvider

logger = logging.getLogger(__name__)

# 港股代码标准化: 0700 -> 0700.HK
def _normalize_hk_symbol(symbol: str) -> str:
    s = symbol.upper().strip()
    if s.endswith(".HK"):
        return s
    # 纯数字 -> 补 4 位 + .HK
    if s.isdigit():
        return f"{s.zfill(4)}.HK"
    return s

# 美股直接使用 ticker（AAPL / MSFT 等）
def _detect_market(symbol: str) -> Market:
    s = symbol.upper()
    if s.endswith(".HK") or (s.isdigit() and len(s) <= 5):
        return Market.HK
    return Market.US

MAJOR_INDICES = {
    Market.US: [
        ("^GSPC", "S&P 500"),
        ("^DJI", "道琼斯"),
        ("^IXIC", "纳斯达克"),
        ("^VIX", "VIX恐慌指数"),
    ],
    Market.HK: [
        ("^HSI", "恒生指数"),
        ("^HSCEI", "国企指数"),
        ("^HSTECH", "恒生科技"),
    ],
}


class YFinanceProvider(BaseMarketProvider):
    """基于 yfinance 的美股/港股数据提供商"""

    def __init__(self):
        try:
            import yfinance as yf
            self._yf = yf
            logger.info("yfinance 初始化成功")
        except ImportError:
            raise ImportError("请安装 yfinance: pip install yfinance")

    def _resolve_symbol(self, symbol: str) -> tuple[str, Market]:
        s = symbol.upper().strip()
        market = _detect_market(s)
        if market == Market.HK:
            return _normalize_hk_symbol(s), Market.HK
        return s, Market.US

    async def get_quote(self, symbol: str) -> Optional[Quote]:
        yf_symbol, market = self._resolve_symbol(symbol)
        loop = asyncio.get_event_loop()
        try:
            ticker = self._yf.Ticker(yf_symbol)
            info = await loop.run_in_executor(None, lambda: ticker.fast_info)
            hist = await loop.run_in_executor(
                None, lambda: ticker.history(period="2d", interval="1d")
            )
            if hist.empty:
                return None

            last = hist.iloc[-1]
            prev = hist.iloc[-2] if len(hist) > 1 else last
            price = float(info.last_price or last["Close"])
            prev_close = float(prev["Close"])
            change = price - prev_close
            change_pct = (change / prev_close * 100) if prev_close else 0

            currency = "HKD" if market == Market.HK else "USD"
            meta = await loop.run_in_executor(None, lambda: ticker.info)

            return Quote(
                symbol=yf_symbol,
                name=meta.get("shortName") or meta.get("longName") or yf_symbol,
                market=market,
                price=price,
                change=change,
                change_pct=change_pct,
                open=float(last.get("Open", 0)),
                high=float(last.get("High", 0)),
                low=float(last.get("Low", 0)),
                prev_close=prev_close,
                volume=float(last.get("Volume", 0)),
                turnover=float(last.get("Volume", 0)) * price,
                currency=currency,
                timestamp=datetime.now(),
                pe_ratio=_safe_float(meta.get("trailingPE")),
                pb_ratio=_safe_float(meta.get("priceToBook")),
                market_cap=_safe_float(meta.get("marketCap")),
            )
        except Exception as e:
            logger.error(f"获取行情失败 {symbol}: {e}")
            return None

    async def get_history(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        period: str = "daily",
        adjust: str = "qfq",
    ) -> List[HistoricalBar]:
        yf_symbol, _ = self._resolve_symbol(symbol)
        interval_map = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}
        interval = interval_map.get(period, "1d")
        loop = asyncio.get_event_loop()
        try:
            ticker = self._yf.Ticker(yf_symbol)
            df = await loop.run_in_executor(
                None,
                lambda: ticker.history(
                    start=start_date, end=end_date, interval=interval, auto_adjust=True
                ),
            )
            bars = []
            for ts, row in df.iterrows():
                bars.append(HistoricalBar(
                    date=ts.strftime("%Y-%m-%d"),
                    open=float(row.get("Open", 0)),
                    high=float(row.get("High", 0)),
                    low=float(row.get("Low", 0)),
                    close=float(row.get("Close", 0)),
                    volume=float(row.get("Volume", 0)),
                ))
            return bars
        except Exception as e:
            logger.error(f"获取历史数据失败 {symbol}: {e}")
            return []

    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        yf_symbol, market = self._resolve_symbol(symbol)
        loop = asyncio.get_event_loop()
        try:
            ticker = self._yf.Ticker(yf_symbol)
            info = await loop.run_in_executor(None, lambda: ticker.info)
            currency = info.get("currency", "USD")
            return StockInfo(
                symbol=yf_symbol,
                name=info.get("shortName") or info.get("longName", yf_symbol),
                market=market,
                currency=currency,
                sector=info.get("sector", ""),
                industry=info.get("industry", ""),
                extra=info,
            )
        except Exception as e:
            logger.error(f"获取股票信息失败 {symbol}: {e}")
            return None

    async def get_index_quotes(self) -> List[MarketIndex]:
        results = []
        all_indices = MAJOR_INDICES[Market.US] + MAJOR_INDICES[Market.HK]
        loop = asyncio.get_event_loop()
        for yf_sym, name in all_indices:
            try:
                ticker = self._yf.Ticker(yf_sym)
                hist = await loop.run_in_executor(
                    None, lambda t=ticker: t.history(period="2d", interval="1d")
                )
                if hist.empty:
                    continue
                last = hist.iloc[-1]
                prev = hist.iloc[-2] if len(hist) > 1 else last
                price = float(last["Close"])
                prev_close = float(prev["Close"])
                change_pct = (price - prev_close) / prev_close * 100 if prev_close else 0
                results.append(MarketIndex(
                    symbol=yf_sym,
                    name=name,
                    price=price,
                    change_pct=change_pct,
                    timestamp=datetime.now(),
                ))
            except Exception as e:
                logger.warning(f"获取指数 {yf_sym} 失败: {e}")
        return results


def _safe_float(val) -> Optional[float]:
    try:
        v = float(val)
        return None if v != v else v
    except (TypeError, ValueError):
        return None
