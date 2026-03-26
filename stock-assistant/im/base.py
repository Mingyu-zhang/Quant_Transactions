"""
IM 适配器抽象基类
"""
from abc import ABC, abstractmethod
from ..im.engine import MessageEngine


class BaseIMAdapter(ABC):
    """IM 适配器基类"""

    def __init__(self, engine: MessageEngine):
        self._engine = engine

    @abstractmethod
    async def start(self):
        """启动监听"""
        ...

    @abstractmethod
    async def stop(self):
        """停止"""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...
