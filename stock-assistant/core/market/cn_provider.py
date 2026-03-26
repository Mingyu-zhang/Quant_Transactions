"""
A 股数据提供商
优先使用 akshare（无需 token），可切换为 tushare / baostock
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import List, Optional

from ..models import Quote, HistoricalBar, StockInfo, Market, MarketIndex
from .base import BaseMarketProvider

logger = logging.getLogger(__name__)


def _normalize_cn_symbol(symbol: str) -> tuple[str, str]:
    """
    将用户输入的 A 股代码标准化
    例: 600519 -> (600519, 600519.SH)
        000001.SZ -> (000001, 000001.SZ)
        SH600519 -> (600519, 600519.SH)
    返回: (raw_code, full_code)
    """
    s = symbol.upper().strip()
    if s.startswith("SH") or s.startswith("SZ"):
        raw = s[2:]
        suffix = s[:2]
        return raw, f"{raw}.{suffix}"
    if "." in s:
        return s.split(".")[0], s
    # 推断交易所
    if s.startswith(("6", "9")):
        return s, f"{s}.SH"
    return s, f"{s}.SZ"


class AkShareProvider(BaseMarketProvider):
    """基于 akshare 的 A 股数据提供商"""

    def __init__(self):
        try:
            import akshare as ak
            self._ak = ak
            logger.info("AkShare 初始化成功")
        except ImportError:
            raise ImportError("请安装 akshare: pip install akshare")

    async def get_quote(self, symbol: str) -> Optional[Quote]:
        raw, full = _normalize_cn_symbol(symbol)
        loop = asyncio.get_event_loop()
        try:
            df = await loop.run_in_executor(
                None, lambda: self._ak.stock_zh_a_spot_em()
            )
            # 字段: 代码, 名称, 最新价, 涨跌幅, 涨跌额, 成交量, 成交额, 振幅, 最高, 最低, 今开, 昨收, ...
            row = df[df["代码"] == raw]
            if row.empty:
                return None
            r = row.iloc[0]
            return Quote(
                symbol=full,
                name=str(r.get("名称", "")),
                market=Market.CN,
                price=float(r.get("最新价", 0)),
                change=float(r.get("涨跌额", 0)),
                change_pct=float(r.get("涨跌幅", 0)),
                open=float(r.get("今开", 0)),
                high=float(r.get("最高", 0)),
                low=float(r.get("最低", 0)),
                prev_close=float(r.get("昨收", 0)),
                volume=float(r.get("成交量", 0)),
                turnover=float(r.get("成交额", 0)),
                currency="CNY",
                timestamp=datetime.now(),
                pe_ratio=_safe_float(r.get("市盈率-动态")),
                pb_ratio=_safe_float(r.get("市净率")),
                market_cap=_safe_float(r.get("总市值")),
            )
        except Exception as e:
            logger.error(f"获取 A 股行情失败 {symbol}: {e}")
            return None

    async def get_history(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        period: str = "daily",
        adjust: str = "qfq",
    ) -> List[HistoricalBar]:
        raw, _ = _normalize_cn_symbol(symbol)
        adjust_map = {"qfq": "qfq", "hfq": "hfq", "none": ""}
        ak_adjust = adjust_map.get(adjust, "qfq")
        period_map = {"daily": "daily", "weekly": "weekly", "monthly": "monthly"}
        ak_period = period_map.get(period, "daily")

        loop = asyncio.get_event_loop()
        try:
            df = await loop.run_in_executor(
                None,
                lambda: self._ak.stock_zh_a_hist(
                    symbol=raw,
                    period=ak_period,
                    start_date=start_date.replace("-", ""),
                    end_date=end_date.replace("-", ""),
                    adjust=ak_adjust,
                ),
            )
            bars = []
            for _, row in df.iterrows():
                bars.append(HistoricalBar(
                    date=str(row.get("日期", "")),
                    open=float(row.get("开盘", 0)),
                    high=float(row.get("最高", 0)),
                    low=float(row.get("最低", 0)),
                    close=float(row.get("收盘", 0)),
                    volume=float(row.get("成交量", 0)),
                    turnover=float(row.get("成交额", 0)),
                ))
            return bars
        except Exception as e:
            logger.error(f"获取 A 股历史数据失败 {symbol}: {e}")
            return []

    async def get_stock_info(self, symbol: str) -> Optional[StockInfo]:
        raw, full = _normalize_cn_symbol(symbol)
        loop = asyncio.get_event_loop()
        try:
            df = await loop.run_in_executor(
                None, lambda: self._ak.stock_individual_info_em(symbol=raw)
            )
            info_dict = dict(zip(df.iloc[:, 0], df.iloc[:, 1]))
            return StockInfo(
                symbol=full,
                name=info_dict.get("股票简称", ""),
                market=Market.CN,
                currency="CNY",
                sector=info_dict.get("行业", ""),
                list_date=info_dict.get("上市时间", ""),
                extra=info_dict,
            )
        except Exception as e:
            logger.error(f"获取股票基本信息失败 {symbol}: {e}")
            return None

    async def search_stocks(self, keyword: str) -> List[StockInfo]:
        loop = asyncio.get_event_loop()
        try:
            df = await loop.run_in_executor(
                None, lambda: self._ak.stock_zh_a_spot_em()
            )
            mask = df["名称"].str.contains(keyword, na=False) | df["代码"].str.contains(keyword, na=False)
            results = []
            for _, r in df[mask].head(10).iterrows():
                raw = str(r["代码"])
                suffix = "SH" if raw.startswith(("6", "9")) else "SZ"
                results.append(StockInfo(
                    symbol=f"{raw}.{suffix}",
                    name=str(r["名称"]),
                    market=Market.CN,
                    currency="CNY",
                ))
            return results
        except Exception as e:
            logger.error(f"搜索股票失败 {keyword}: {e}")
            return []

    async def get_index_quotes(self) -> List[MarketIndex]:
        """获取 A 股主要指数"""
        indices = [
            ("000001", "上证指数"),
            ("399001", "深证成指"),
            ("399006", "创业板指"),
            ("000300", "沪深300"),
            ("000016", "上证50"),
        ]
        loop = asyncio.get_event_loop()
        result = []
        try:
            df = await loop.run_in_executor(
                None, lambda: self._ak.stock_zh_index_spot_em(symbol="沪深重要指数")
            )
            for code, name in indices:
                row = df[df["代码"] == code]
                if not row.empty:
                    r = row.iloc[0]
                    result.append(MarketIndex(
                        symbol=code,
                        name=name,
                        price=float(r.get("最新价", 0)),
                        change_pct=float(r.get("涨跌幅", 0)),
                        timestamp=datetime.now(),
                    ))
        except Exception as e:
            logger.warning(f"获取指数行情失败: {e}")
        return result


def _safe_float(val) -> Optional[float]:
    try:
        v = float(val)
        return None if v != v else v  # NaN check
    except (TypeError, ValueError):
        return None
