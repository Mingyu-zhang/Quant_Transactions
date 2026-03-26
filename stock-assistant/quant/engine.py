"""
量化交易扩展模块骨架
提供策略基类、回测接口、信号生成框架
扩展方向: backtrader / vnpy / qmt / 自定义
"""
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


# ===== 交易信号 =====
@dataclass
class Signal:
    """交易信号"""
    symbol: str
    action: str          # BUY | SELL | HOLD
    price: float
    quantity: float
    timestamp: datetime
    reason: str = ""
    confidence: float = 0.0    # 0~1
    extra: dict = field(default_factory=dict)


# ===== 持仓 =====
@dataclass
class Position:
    symbol: str
    quantity: float
    avg_cost: float
    current_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def unrealized_pnl(self) -> float:
        return (self.current_price - self.avg_cost) * self.quantity

    @property
    def unrealized_pnl_pct(self) -> float:
        return (self.current_price / self.avg_cost - 1) * 100 if self.avg_cost else 0


# ===== 策略基类 =====
class BaseStrategy(ABC):
    """量化策略基类"""

    def __init__(self, name: str, symbols: List[str], params: Dict[str, Any] = None):
        self.name = name
        self.symbols = symbols
        self.params = params or {}
        self._positions: Dict[str, Position] = {}
        self._signals: List[Signal] = []
        self._cash = self.params.get("initial_cash", 1_000_000)

    @abstractmethod
    async def on_bar(self, symbol: str, bar) -> Optional[Signal]:
        """K 线回调，返回交易信号（如有）"""
        ...

    async def on_quote(self, quote) -> Optional[Signal]:
        """行情回调（Tick 级策略可重写）"""
        return None

    def log(self, msg: str):
        logger.info(f"[Strategy:{self.name}] {msg}")

    @property
    def positions(self) -> Dict[str, Position]:
        return self._positions


# ===== 回测引擎骨架 =====
class BacktestEngine:
    """
    简单回测引擎
    生产场景可替换为 backtrader / vectorbt / quantstats
    """

    def __init__(self, strategy: BaseStrategy, initial_cash: float = 1_000_000):
        self._strategy = strategy
        self._cash = initial_cash
        self._positions: Dict[str, Position] = {}
        self._trade_history: List[dict] = []
        self._equity_curve: List[tuple] = []

    async def run(self, bars_by_symbol: Dict[str, List]) -> dict:
        """
        执行回测
        bars_by_symbol: {symbol: [HistoricalBar, ...]}
        """
        # 收集所有日期并排序
        all_dates = sorted(set(
            b.date
            for bars in bars_by_symbol.values()
            for b in bars
        ))

        for date in all_dates:
            for symbol, bars in bars_by_symbol.items():
                bar = next((b for b in bars if b.date == date), None)
                if not bar:
                    continue
                signal = await self._strategy.on_bar(symbol, bar)
                if signal:
                    await self._execute_signal(signal, bar)

            # 记录资产曲线
            equity = self._cash + sum(
                p.quantity * bars_by_symbol.get(sym, [{}])[-1].close
                for sym, p in self._positions.items()
                if bars_by_symbol.get(sym)
            )
            self._equity_curve.append((date, equity))

        return self._generate_report()

    async def _execute_signal(self, signal: Signal, bar):
        if signal.action == "BUY":
            cost = signal.price * signal.quantity
            if cost <= self._cash:
                self._cash -= cost
                if signal.symbol not in self._positions:
                    self._positions[signal.symbol] = Position(
                        symbol=signal.symbol,
                        quantity=signal.quantity,
                        avg_cost=signal.price,
                    )
                else:
                    pos = self._positions[signal.symbol]
                    total_cost = pos.avg_cost * pos.quantity + cost
                    pos.quantity += signal.quantity
                    pos.avg_cost = total_cost / pos.quantity
                self._trade_history.append({
                    "date": bar.date, "symbol": signal.symbol,
                    "action": "BUY", "price": signal.price, "qty": signal.quantity,
                    "reason": signal.reason,
                })
        elif signal.action == "SELL":
            pos = self._positions.get(signal.symbol)
            if pos and pos.quantity >= signal.quantity:
                self._cash += signal.price * signal.quantity
                pos.quantity -= signal.quantity
                if pos.quantity <= 0:
                    del self._positions[signal.symbol]
                self._trade_history.append({
                    "date": bar.date, "symbol": signal.symbol,
                    "action": "SELL", "price": signal.price, "qty": signal.quantity,
                    "reason": signal.reason,
                })

    def _generate_report(self) -> dict:
        if not self._equity_curve:
            return {}
        initial = self._equity_curve[0][1]
        final = self._equity_curve[-1][1]
        returns_pct = (final / initial - 1) * 100 if initial else 0

        # 最大回撤
        peak = initial
        max_dd = 0.0
        for _, eq in self._equity_curve:
            if eq > peak:
                peak = eq
            dd = (peak - eq) / peak if peak else 0
            max_dd = max(max_dd, dd)

        return {
            "initial_cash": initial,
            "final_equity": round(final, 2),
            "total_return_pct": round(returns_pct, 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "total_trades": len(self._trade_history),
            "trade_history": self._trade_history[-20:],  # 最近20笔
            "equity_curve": self._equity_curve[-100:],
        }


# ===== 示例策略: 双均线金叉 =====
class DualMACrossStrategy(BaseStrategy):
    """
    双均线金叉策略（示例）
    参数: fast_period, slow_period
    """

    def __init__(self, symbols: List[str], fast: int = 5, slow: int = 20):
        super().__init__(
            name="DualMACross",
            symbols=symbols,
            params={"fast": fast, "slow": slow},
        )
        self._price_history: Dict[str, List[float]] = {s: [] for s in symbols}

    async def on_bar(self, symbol: str, bar) -> Optional[Signal]:
        prices = self._price_history[symbol]
        prices.append(bar.close)

        fast = self.params["fast"]
        slow = self.params["slow"]

        if len(prices) < slow:
            return None

        ma_fast = sum(prices[-fast:]) / fast
        ma_slow = sum(prices[-slow:]) / slow
        ma_fast_prev = sum(prices[-fast-1:-1]) / fast
        ma_slow_prev = sum(prices[-slow-1:-1]) / slow

        # 金叉买入
        if ma_fast_prev <= ma_slow_prev and ma_fast > ma_slow:
            return Signal(
                symbol=symbol,
                action="BUY",
                price=bar.close,
                quantity=100,
                timestamp=datetime.now(),
                reason=f"MA{fast}/MA{slow}金叉",
                confidence=0.6,
            )
        # 死叉卖出
        elif ma_fast_prev >= ma_slow_prev and ma_fast < ma_slow:
            pos = self._positions.get(symbol)
            if pos:
                return Signal(
                    symbol=symbol,
                    action="SELL",
                    price=bar.close,
                    quantity=pos.quantity,
                    timestamp=datetime.now(),
                    reason=f"MA{fast}/MA{slow}死叉",
                    confidence=0.6,
                )
        return None
