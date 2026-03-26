"""
快速测试脚本 - 无需配置任何 API Key
测试行情数据获取（A股/港股/美股）和技术指标计算
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


async def test_cn_stock():
    """测试 A 股数据"""
    print("\n=== 测试 A 股行情（茅台 600519）===")
    try:
        from core.market.cn_provider import AkShareProvider
        provider = AkShareProvider()
        quote = await provider.get_quote("600519")
        if quote:
            print(quote.to_brief())
        else:
            print("未获取到数据")
    except Exception as e:
        print(f"❌ 失败: {e}")


async def test_us_stock():
    """测试美股数据"""
    print("\n=== 测试美股行情（苹果 AAPL）===")
    try:
        from core.market.us_hk_provider import YFinanceProvider
        provider = YFinanceProvider()
        quote = await provider.get_quote("AAPL")
        if quote:
            print(quote.to_brief())
        else:
            print("未获取到数据")
    except Exception as e:
        print(f"❌ 失败: {e}")


async def test_hk_stock():
    """测试港股数据"""
    print("\n=== 测试港股行情（腾讯 0700.HK）===")
    try:
        from core.market.us_hk_provider import YFinanceProvider
        provider = YFinanceProvider()
        quote = await provider.get_quote("0700.HK")
        if quote:
            print(quote.to_brief())
        else:
            print("未获取到数据")
    except Exception as e:
        print(f"❌ 失败: {e}")


async def test_router():
    """测试路由器自动识别市场"""
    print("\n=== 测试路由器（自动识别市场）===")
    from core.market.router import create_router
    router = create_router()

    symbols = ["600519", "TSLA", "0700.HK"]
    for sym in symbols:
        quote = await router.get_quote(sym)
        if quote:
            print(f"✅ {sym} ({quote.market.value}): {quote.price} {quote.currency}  {quote.change_pct:+.2f}%")
        else:
            print(f"❌ {sym}: 获取失败")


async def test_technical_analysis():
    """测试技术指标计算"""
    print("\n=== 测试技术分析 ===")
    from core.analysis.indicators import rsi, macd, compute_summary
    from core.models import HistoricalBar
    from datetime import date, timedelta

    # 模拟 60 日收盘价
    prices = [100 + i * 0.5 + (i % 5 - 2) * 2 for i in range(60)]
    bars = [
        HistoricalBar(
            date=(date.today() - timedelta(days=60-i)).isoformat(),
            open=p - 1, high=p + 2, low=p - 2, close=p, volume=1000000
        )
        for i, p in enumerate(prices)
    ]

    summary = compute_summary(bars)
    print(f"RSI(14): {summary.get('rsi')}")
    print(f"MA20: {summary.get('sma20')}")
    print(f"MA60: {summary.get('sma60')}")
    print(f"技术信号: {summary.get('signals')}")


async def test_mock_engine():
    """测试消息引擎（Mock LLM）"""
    print("\n=== 测试消息引擎（Mock LLM）===")
    from core.market.router import create_router
    from llm.manager import LLMManager, MockLLMProvider
    from im.engine import MessageEngine

    router = create_router()
    llm_manager = LLMManager()
    llm_manager.register("mock", MockLLMProvider(), is_default=True)
    engine = MessageEngine(router=router, llm_manager=llm_manager)

    # 测试帮助指令
    resp = await engine.process("帮助")
    print(resp[:200] + "...")

    # 测试行情查询
    resp = await engine.process("q AAPL")
    print(resp)


async def main():
    print("🧪 股票信息系统 - 功能测试")
    print("=" * 50)

    # 选择要运行的测试
    tests = [
        ("技术分析（无需网络）", test_technical_analysis),
        ("消息引擎", test_mock_engine),
        ("美股行情", test_us_stock),
        ("港股行情", test_hk_stock),
        ("路由器", test_router),
        # ("A股行情", test_cn_stock),   # akshare 获取全量数据较慢，按需开启
    ]

    for name, test_fn in tests:
        try:
            await test_fn()
        except Exception as e:
            print(f"❌ {name} 测试失败: {e}")

    print("\n" + "=" * 50)
    print("测试完成！")


if __name__ == "__main__":
    asyncio.run(main())
