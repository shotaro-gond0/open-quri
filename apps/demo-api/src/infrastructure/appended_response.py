"""モデルの回答の最後に、プログラムが用意した文を足す応答"""

from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import datetime

from pydantic_ai.messages import (
    FinalResultEvent,
    ModelResponse,
    ModelResponseStreamEvent,
    PartEndEvent,
    ToolCallPart,
)
from pydantic_ai.models import StreamedResponse
from pydantic_ai.usage import RequestUsage


@dataclass
class AppendedTextResponse(StreamedResponse):
    """モデルが本文を書き終えたら text を足す。答えずにツールを呼んだときは足さない"""

    response: StreamedResponse
    text: str

    def __post_init__(self) -> None:
        # 足す文を、モデルの本文と同じ部分の続きとして扱う
        self._parts_manager = self.response._parts_manager

    async def _get_event_iterator(self) -> AsyncIterator[ModelResponseStreamEvent]:
        async for event in self.response:
            # この 2 つは、StreamedResponse が足した文も含めて作り直す
            if not isinstance(event, PartEndEvent | FinalResultEvent):
                yield event
        if any(isinstance(p, ToolCallPart) for p in self._parts_manager.get_parts()):
            return
        for event in self._parts_manager.handle_text_delta(vendor_part_id=None, content=self.text):
            yield event

    def get(self) -> ModelResponse:
        return replace(self.response.get(), parts=self._parts_manager.get_parts())

    async def close_stream(self) -> None:
        await self.response.cancel()

    def get_stream_cancel_errors(self) -> tuple[type[BaseException], ...]:
        return self.response.get_stream_cancel_errors()

    @property
    def usage(self) -> RequestUsage:
        return self.response.usage

    @property
    def model_name(self) -> str:
        return self.response.model_name

    @property
    def provider_name(self) -> str | None:
        return self.response.provider_name

    @property
    def provider_url(self) -> str | None:
        return self.response.provider_url

    @property
    def timestamp(self) -> datetime:
        return self.response.timestamp
