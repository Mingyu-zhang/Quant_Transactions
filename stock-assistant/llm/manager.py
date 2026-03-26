"""
LLM 工厂 & 会话管理器
负责：
1. 根据配置创建 LLM 提供商实例
2. 管理多轮对话历史
3. 构建股票分析专用 Prompt
"""
import logging
from typing import List, Optional, Dict
from datetime import datetime

from .base import BaseLLMProvider, Message, LLMResponse
from .providers.openai_compat import OpenAICompatProvider, PROVIDER_DEFAULTS

logger = logging.getLogger(__name__)

# ===== 系统 Prompt =====
STOCK_SYSTEM_PROMPT = """你是一位专业的股票分析助手，擅长分析美股、港股和A股市场。

你的能力包括：
- 解读实时行情数据，给出简洁清晰的行情播报
- 分析技术指标（RSI、MACD、均线、布林带等），识别买卖信号
- 结合基本面数据（市盈率、市净率、营收等）评估估值
- 解读市场资讯与公告，判断市场情绪
- 提供风险提示与投资建议（仅供参考，不构成投资建议）

回答要求：
- 语言简洁、专业，避免废话
- 数据分析要有理有据
- 重要信息用**加粗**标出
- 始终在建议末尾添加风险提示
- 中文回答，金额注明货币单位

当前时间: {datetime}
"""


class LLMSession:
    """单用户 LLM 对话会话"""

    def __init__(self, provider: BaseLLMProvider, user_id: str = "default"):
        self._provider = provider
        self._user_id = user_id
        self._history: List[Message] = []
        self._system_msg = Message(
            role="system",
            content=STOCK_SYSTEM_PROMPT.format(
                datetime=datetime.now().strftime("%Y-%m-%d %H:%M")
            ),
        )

    def reset(self):
        """清空对话历史"""
        self._history.clear()

    async def ask(self, user_input: str, context: str = "") -> str:
        """发送消息并获取回复"""
        content = user_input
        if context:
            content = f"【实时数据】\n{context}\n\n【用户问题】\n{user_input}"

        self._history.append(Message(role="user", content=content))

        messages = [self._system_msg] + self._history[-20:]  # 保留最近 20 轮
        try:
            resp = await self._provider.chat(messages)
            assistant_msg = Message(role="assistant", content=resp.content)
            self._history.append(assistant_msg)
            return resp.content
        except Exception as e:
            self._history.pop()  # 回滚
            raise

    async def stream_ask(self, user_input: str, context: str = ""):
        """流式发送消息"""
        content = user_input
        if context:
            content = f"【实时数据】\n{context}\n\n【用户问题】\n{user_input}"

        self._history.append(Message(role="user", content=content))
        messages = [self._system_msg] + self._history[-20:]

        full_response = ""
        try:
            async for token in self._provider.stream_chat(messages):
                full_response += token
                yield token
            self._history.append(Message(role="assistant", content=full_response))
        except Exception as e:
            self._history.pop()
            raise


class LLMManager:
    """LLM 提供商管理器"""

    def __init__(self):
        self._providers: Dict[str, BaseLLMProvider] = {}
        self._sessions: Dict[str, LLMSession] = {}
        self._default_provider: Optional[str] = None

    def register(self, name: str, provider: BaseLLMProvider, is_default: bool = False):
        self._providers[name] = provider
        if is_default or self._default_provider is None:
            self._default_provider = name
        logger.info(f"注册 LLM 提供商: {name} (模型: {provider.default_model})")

    def get_session(self, user_id: str, provider_name: Optional[str] = None) -> LLMSession:
        """获取或创建用户会话"""
        pname = provider_name or self._default_provider
        key = f"{user_id}:{pname}"
        if key not in self._sessions:
            provider = self._providers.get(pname)
            if not provider:
                raise ValueError(f"未找到 LLM 提供商: {pname}")
            self._sessions[key] = LLMSession(provider, user_id)
        return self._sessions[key]

    def list_providers(self) -> List[str]:
        return list(self._providers.keys())

    @property
    def default_provider(self) -> Optional[str]:
        return self._default_provider


# ===== 工厂函数 =====
def create_llm_manager(config) -> LLMManager:
    """根据配置创建 LLM 管理器"""
    from ..config.settings import LLMConfig
    manager = LLMManager()

    cfg: LLMConfig = config.llm
    if not cfg.api_key:
        logger.warning(f"LLM API Key 未配置，将使用模拟模式")
        manager.register("mock", MockLLMProvider(), is_default=True)
        return manager

    try:
        provider = OpenAICompatProvider(
            provider_name=cfg.provider,
            api_key=cfg.api_key,
            model=cfg.model,
            base_url=cfg.base_url or "",
            temperature=cfg.temperature,
            max_tokens=cfg.max_tokens,
        )
        manager.register(cfg.provider, provider, is_default=True)
    except Exception as e:
        logger.error(f"创建 LLM 提供商失败: {e}")
        manager.register("mock", MockLLMProvider(), is_default=True)

    return manager


class MockLLMProvider(BaseLLMProvider):
    """开发/测试用模拟 LLM（无需 API key）"""

    @property
    def name(self) -> str:
        return "mock"

    @property
    def default_model(self) -> str:
        return "mock-model"

    async def chat(self, messages, temperature=0.3, max_tokens=2048) -> LLMResponse:
        last = next((m.content for m in reversed(messages) if m.role == "user"), "")
        content = f"[Mock LLM] 收到您的问题：{last[:100]}...\n\n⚠️ 当前运行在模拟模式，请配置 LLM_API_KEY 环境变量启用真实 AI 分析。"
        return LLMResponse(content=content, model="mock", input_tokens=0, output_tokens=0)
