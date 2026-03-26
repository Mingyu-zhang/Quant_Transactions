# 📊 股票信息系统

> 基于 Python 的多市场股票查询与 AI 分析系统，支持美股、港股、A股，可通过多种 IM 软件交互，支持可插拔 LLM 绑定，并为量化交易提供扩展接口。

---

## 🏗 系统架构

```
stock-assistant/
├── main.py                     # 主入口
├── config/
│   └── settings.py             # 配置管理（环境变量）
├── core/
│   ├── models.py               # 统一数据模型
│   ├── market/
│   │   ├── base.py             # 提供商抽象接口
│   │   ├── cn_provider.py      # A股 (akshare)
│   │   ├── us_hk_provider.py   # 美股/港股 (yfinance)
│   │   └── router.py           # 市场路由器（自动识别代码）
│   └── analysis/
│       └── indicators.py       # 技术指标 (RSI/MACD/BB/均线)
├── llm/
│   ├── base.py                 # LLM 抽象接口
│   ├── manager.py              # 会话管理 + 工厂
│   └── providers/
│       └── openai_compat.py    # OpenAI 兼容（覆盖所有主流服务）
├── im/
│   ├── engine.py               # 消息处理引擎（IM共享）
│   ├── base.py                 # IM 适配器抽象
│   └── adapters/
│       ├── cli_adapter.py      # 命令行交互
│       ├── telegram_adapter.py # Telegram Bot
│       ├── feishu_adapter.py   # 飞书机器人
│       └── slack_adapter.py    # Slack Bot
└── quant/
    └── engine.py               # 量化扩展（策略/回测/信号）
```

---

## 🚀 快速开始

### 1. 安装依赖

```bash
cd stock-assistant
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，至少填写 LLM_API_KEY
```

### 3. 运行（命令行模式，无需 API Key 即可测试）

```bash
# 直接运行（CLI 模式，只需行情数据无需 LLM）
python main.py

# 或先运行快速功能测试
python test_quick.py
```

---

## 💬 支持指令

| 指令 | 示例 | 说明 |
|------|------|------|
| `行情 代码` | `行情 600519` | 查询实时行情 |
| `q AAPL` | `q TSLA` | 快速查询（支持美股/港股/A股） |
| `分析 代码` | `分析 0700.HK` | 技术分析 + AI 解读 |
| `历史 代码 周期` | `历史 AAPL 30d` | 历史 K 线 |
| `指数` | `指数` | 主要指数行情 |
| `搜索 关键词` | `搜索 新能源` | 股票搜索 |
| `切换 deepseek` | `切换 qwen` | 切换 LLM |
| `清空` | `清空` | 清空对话历史 |
| 自由提问 | `茅台最近走势？` | AI 自由对话 |

---

## 🤖 支持的 LLM 提供商

在 `.env` 中设置 `LLM_PROVIDER` 和 `LLM_API_KEY`：

| Provider | 说明 |
|----------|------|
| `openai` | GPT-4o / GPT-4o-mini |
| `deepseek` | DeepSeek-V3 / Chat |
| `qwen` | 通义千问 Turbo/Plus |
| `zhipu` | 智谱 GLM-4 |
| `moonshot` | Moonshot (Kimi) |
| `ollama` | 本地 Ollama（无需 key） |
| `groq` | Groq 免费推理加速 |
| `siliconflow` | 硅基流动（多模型） |

---

## 📱 支持的 IM 平台

在 `.env` 的 `IM_ENABLED` 中逗号分隔配置：

### 命令行（无需配置）
```env
IM_ENABLED=cli
```

### Telegram Bot
```env
IM_ENABLED=telegram
TELEGRAM_BOT_TOKEN=your_token
TELEGRAM_ADMIN_IDS=123456789   # 可选白名单
```
> 在 [@BotFather](https://t.me/BotFather) 创建 Bot 获取 Token

### 飞书
```env
IM_ENABLED=feishu
FEISHU_APP_ID=cli_xxx
FEISHU_APP_SECRET=xxx
FEISHU_VERIFICATION_TOKEN=xxx
WEBHOOK_PORT=8080
```
> 在飞书开放平台创建应用，将 `http://your_server:8080/webhook/feishu` 配置为事件订阅地址

### Slack
```env
IM_ENABLED=slack
SLACK_BOT_TOKEN=xoxb-xxx
SLACK_SIGNING_SECRET=xxx
WEBHOOK_PORT=8080
```

### 同时启用多个
```env
IM_ENABLED=telegram,feishu,cli
```

---

## 📈 量化交易扩展

设置 `QUANT_ENABLED=true` 启用量化模块。

```python
# 继承 BaseStrategy 自定义策略
from quant.engine import BaseStrategy, Signal

class MyStrategy(BaseStrategy):
    async def on_bar(self, symbol, bar):
        # 自定义信号逻辑
        ...

# 运行回测
from quant.engine import BacktestEngine
engine = BacktestEngine(strategy=MyStrategy(["600519"]))
report = await engine.run(bars_by_symbol)
```

内置示例策略：`DualMACrossStrategy`（双均线金叉）

---

## 🔧 扩展开发

### 添加新数据源
继承 `core/market/base.py` 中的 `BaseMarketProvider`，实现 `get_quote` / `get_history` 等方法，在 `router.py` 中注册即可。

### 添加新 LLM
继承 `llm/base.py` 中的 `BaseLLMProvider`，如果是 OpenAI 兼容服务，直接在 `PROVIDER_DEFAULTS` 字典中添加配置即可。

### 添加新 IM 平台
继承 `im/base.py` 中的 `BaseIMAdapter`，实现 `start` / `stop` 方法，并在 `main.py` 的 `build_adapters` 中注册。

---

## ⚠️ 免责声明

本系统提供的所有信息仅供参考，**不构成任何投资建议**。股票投资有风险，请自行判断决策。
