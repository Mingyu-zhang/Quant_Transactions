"""
OpenAI 兼容 LLM 提供商
覆盖: OpenAI / DeepSeek / Qwen / ZhipuAI / Ollama（所有兼容 OpenAI API 格式的服务）
"""
import logging
from typing import List, AsyncIterator

from ..base import BaseLLMProvider, Message, LLMResponse

logger = logging.getLogger(__name__)

# 各服务的默认 base_url 与模型
PROVIDER_DEFAULTS = {
    "openai":    {"base_url": "https://api.openai.com/v1",             "model": "gpt-4o-mini"},
    "deepseek":  {"base_url": "https://api.deepseek.com/v1",           "model": "deepseek-chat"},
    "qwen":      {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-turbo"},
    "zhipu":     {"base_url": "https://open.bigmodel.cn/api/paas/v4",  "model": "glm-4-flash"},
    "moonshot":  {"base_url": "https://api.moonshot.cn/v1",            "model": "moonshot-v1-8k"},
    "ollama":    {"base_url": "http://localhost:11434/v1",             "model": "llama3"},
    "groq":      {"base_url": "https://api.groq.com/openai/v1",        "model": "llama3-8b-8192"},
    "siliconflow": {"base_url": "https://api.siliconflow.cn/v1",       "model": "Qwen/Qwen2.5-7B-Instruct"},
}


class OpenAICompatProvider(BaseLLMProvider):
    """通用 OpenAI 兼容接口提供商"""

    def __init__(
        self,
        provider_name: str,
        api_key: str,
        model: str = "",
        base_url: str = "",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ):
        self._provider_name = provider_name
        defaults = PROVIDER_DEFAULTS.get(provider_name, {})
        self._base_url = base_url or defaults.get("base_url", "https://api.openai.com/v1")
        self._model = model or defaults.get("model", "gpt-4o-mini")
        self._temperature = temperature
        self._max_tokens = max_tokens

        try:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(api_key=api_key, base_url=self._base_url)
        except ImportError:
            raise ImportError("请安装 openai SDK: pip install openai")

    @property
    def name(self) -> str:
        return self._provider_name

    @property
    def default_model(self) -> str:
        return self._model

    async def chat(
        self,
        messages: List[Message],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        oai_msgs = [{"role": m.role, "content": m.content} for m in messages]
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=oai_msgs,
                temperature=temperature or self._temperature,
                max_tokens=max_tokens or self._max_tokens,
            )
            choice = response.choices[0]
            return LLMResponse(
                content=choice.message.content or "",
                model=response.model,
                input_tokens=response.usage.prompt_tokens if response.usage else 0,
                output_tokens=response.usage.completion_tokens if response.usage else 0,
                finish_reason=choice.finish_reason or "stop",
            )
        except Exception as e:
            logger.error(f"LLM 调用失败 [{self._provider_name}]: {e}")
            raise

    async def stream_chat(
        self,
        messages: List[Message],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> AsyncIterator[str]:
        oai_msgs = [{"role": m.role, "content": m.content} for m in messages]
        try:
            stream = await self._client.chat.completions.create(
                model=self._model,
                messages=oai_msgs,
                temperature=temperature or self._temperature,
                max_tokens=max_tokens or self._max_tokens,
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            logger.error(f"流式 LLM 调用失败 [{self._provider_name}]: {e}")
            raise
