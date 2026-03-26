"""
消息处理核心引擎
解析用户输入指令，查询数据，调用 LLM，返回结果
所有 IM 适配器共享此引擎
"""
import logging
import re
from datetime import datetime, timedelta
from typing import Optional

from ..core.market.router import MarketRouter
from ..core.analysis.indicators import compute_summary
from ..llm.manager import LLMManager

logger = logging.getLogger(__name__)

# ===== 指令解析 =====
COMMANDS = {
    "行情": r"^(行情|quote|q)\s+(.+)$",
    "历史": r"^(历史|hist|h)\s+(.+?)(\s+\d+[dwmy])?$",
    "分析": r"^(分析|analyze|a)\s+(.+)$",
    "指数": r"^(指数|index|idx)$",
    "搜索": r"^(搜索|search|s)\s+(.+)$",
    "帮助": r"^(帮助|help|\?)$",
    "切换LLM": r"^(切换|switch)\s+(.+)$",
    "清空": r"^(清空|reset|clear)$",
}

HELP_TEXT = """
📊 **股票助手指令列表**

**行情查询**
• `行情 代码` 或 `q 代码` — 查询实时行情
  例: `行情 600519` | `q AAPL` | `行情 0700.HK`

**技术分析**
• `分析 代码` 或 `a 代码` — 技术分析 + AI 解读
  例: `分析 600519` | `a TSLA`

**历史数据**
• `历史 代码 [周期]` — 查询历史数据
  例: `历史 AAPL 30d` | `历史 600519 3m`

**市场概览**
• `指数` — 查看主要指数行情

**搜索**
• `搜索 关键词` — 搜索股票

**其他**
• `切换 deepseek` — 切换 LLM 提供商
• `清空` — 清空对话历史
• `帮助` — 显示此帮助

**直接提问**
输入任何问题，AI 将直接回答，如：
• "茅台最近走势怎么样？"
• "苹果公司市值多少？"
• "港股恒生科技有什么机会？"
""".strip()


class MessageEngine:
    """消息处理引擎"""

    def __init__(self, router: MarketRouter, llm_manager: LLMManager):
        self._router = router
        self._llm = llm_manager

    async def process(self, user_input: str, user_id: str = "default") -> str:
        """
        处理用户消息
        返回格式化的文本响应
        """
        text = user_input.strip()
        if not text:
            return "请输入指令或问题，发送 `帮助` 查看可用指令。"

        # 解析指令
        for cmd_type, pattern in COMMANDS.items():
            m = re.match(pattern, text, re.IGNORECASE)
            if m:
                return await self._dispatch(cmd_type, m, text, user_id)

        # 非指令 → 交给 LLM 自由问答
        return await self._ask_llm(text, user_id)

    async def _dispatch(self, cmd_type: str, match, raw: str, user_id: str) -> str:
        try:
            if cmd_type == "帮助":
                return HELP_TEXT

            elif cmd_type == "行情":
                symbol = match.group(2).strip()
                return await self._cmd_quote(symbol)

            elif cmd_type == "分析":
                symbol = match.group(2).strip()
                return await self._cmd_analyze(symbol, user_id)

            elif cmd_type == "历史":
                symbol = match.group(2).strip()
                period_str = (match.group(3) or "30d").strip()
                return await self._cmd_history(symbol, period_str)

            elif cmd_type == "指数":
                return await self._cmd_indices()

            elif cmd_type == "搜索":
                keyword = match.group(2).strip()
                return await self._cmd_search(keyword)

            elif cmd_type == "切换LLM":
                provider = match.group(2).strip()
                return self._cmd_switch_llm(provider, user_id)

            elif cmd_type == "清空":
                session = self._llm.get_session(user_id)
                session.reset()
                return "✅ 对话历史已清空。"

        except Exception as e:
            logger.error(f"处理指令 [{cmd_type}] 失败: {e}")
            return f"❌ 处理失败: {str(e)}"

    async def _cmd_quote(self, symbol: str) -> str:
        quote = await self._router.get_quote(symbol)
        if not quote:
            return f"❌ 未找到股票 `{symbol}` 的行情数据，请确认代码格式是否正确。"
        return quote.to_brief()

    async def _cmd_analyze(self, symbol: str, user_id: str) -> str:
        # 1. 获取行情
        quote = await self._router.get_quote(symbol)
        if not quote:
            return f"❌ 未找到股票 `{symbol}`"

        # 2. 获取近 60 日历史
        end = datetime.now()
        start = end - timedelta(days=90)
        bars = await self._router.get_history(
            symbol,
            start.strftime("%Y-%m-%d"),
            end.strftime("%Y-%m-%d"),
        )

        # 3. 技术分析
        ta_summary = compute_summary(bars) if bars else {}
        signals_text = "、".join(ta_summary.get("signals", [])) or "暂无明显信号"

        context = f"""
股票: {quote.name} ({quote.symbol})
当前价格: {quote.price} {quote.currency}
涨跌幅: {quote.change_pct:+.2f}%
市盈率: {quote.pe_ratio or 'N/A'}
市净率: {quote.pb_ratio or 'N/A'}
市值: {quote.market_cap or 'N/A'}

技术指标（近90日日K）:
- RSI(14): {ta_summary.get('rsi', 'N/A')}
- MA20: {ta_summary.get('sma20', 'N/A')}
- MA60: {ta_summary.get('sma60', 'N/A')}
- MACD DIF: {ta_summary.get('macd_dif', 'N/A')}
- MACD DEA: {ta_summary.get('macd_dea', 'N/A')}
技术信号: {signals_text}
""".strip()

        session = self._llm.get_session(user_id)
        return await session.ask(
            f"请对 {quote.name}({quote.symbol}) 进行技术面和基本面综合分析，给出操作建议。",
            context=context,
        )

    async def _cmd_history(self, symbol: str, period_str: str) -> str:
        # 解析周期: 30d / 3m / 1y
        match = re.match(r"(\d+)([dwmy]?)", period_str.lower())
        if not match:
            days = 30
        else:
            num = int(match.group(1))
            unit = match.group(2) or "d"
            days = {"d": num, "w": num * 7, "m": num * 30, "y": num * 365}.get(unit, num)

        end = datetime.now()
        start = end - timedelta(days=days)
        bars = await self._router.get_history(
            symbol, start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
        )
        if not bars:
            return f"❌ 未获取到 `{symbol}` 的历史数据"

        lines = [f"📈 **{symbol}** 近 {days} 天历史数据（共 {len(bars)} 条）\n"]
        for b in bars[-10:]:   # 只显示最近 10 条
            lines.append(f"  {b.date}  收{b.close:.2f}  开{b.open:.2f}  高{b.high:.2f}  低{b.low:.2f}  量{b.volume:,.0f}")
        if len(bars) > 10:
            lines.insert(1, f"_（仅展示最近10条，共{len(bars)}条）_\n")
        return "\n".join(lines)

    async def _cmd_indices(self) -> str:
        indices = await self._router.get_all_indices()
        if not indices:
            return "❌ 获取指数数据失败"

        lines = ["🌐 **主要指数行情**\n"]
        for idx in indices:
            sign = "🔴" if idx.change_pct > 0 else ("🟢" if idx.change_pct < 0 else "⚪")
            lines.append(f"  {sign} {idx.name:<10} {idx.price:>10.2f}  {idx.change_pct:+.2f}%")
        lines.append(f"\n_更新: {datetime.now().strftime('%H:%M:%S')}_")
        return "\n".join(lines)

    async def _cmd_search(self, keyword: str) -> str:
        results = await self._router.search_stocks(keyword)
        if not results:
            return f"🔍 未找到与 `{keyword}` 相关的股票"
        lines = [f"🔍 搜索 `{keyword}` 结果：\n"]
        for s in results[:10]:
            lines.append(f"  • **{s.name}** ({s.symbol}) [{s.market.value}] {s.sector}")
        return "\n".join(lines)

    def _cmd_switch_llm(self, provider: str, user_id: str) -> str:
        available = self._llm.list_providers()
        if provider not in available:
            return f"❌ 未找到提供商 `{provider}`。可用: {', '.join(available)}"
        # 切换实际上只需要下次用新 provider 的 session
        session = self._llm.get_session(user_id, provider_name=provider)
        return f"✅ 已切换到 **{provider}**（模型: {session._provider.default_model}）"

    async def _ask_llm(self, text: str, user_id: str) -> str:
        session = self._llm.get_session(user_id)
        return await session.ask(text)
