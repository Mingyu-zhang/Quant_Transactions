"""
LLM 适配层抽象接口
所有 LLM 提供商必须实现此基类
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, AsyncIterator


@dataclass
class Message:
    role: str   # system | user | assistant
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    finish_reason: str = "stop"


class BaseLLMProvider(ABC):
    """LLM 提供商抽象基类"""

    @abstractmethod
    async def chat(
        self,
        messages: List[Message],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """标准对话接口"""
        ...

    async def stream_chat(
        self,
        messages: List[Message],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> AsyncIterator[str]:
        """流式对话（可选实现）"""
        resp = await self.chat(messages, temperature, max_tokens)
        yield resp.content

    @property
    @abstractmethod
    def name(self) -> str:
        """提供商名称"""
        ...

    @property
    @abstractmethod
    def default_model(self) -> str:
        ...
