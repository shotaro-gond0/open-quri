"""Bedrock の Nova でチャットに答えるための、モデルの調整

Nova は、指示しても教材を検索せずに答えたり、思考の文（<thinking>〜</thinking>）を本文に書いたりする。
指示に頼らず、次の 2 つをプログラムで行う。OpenAI と Gemini の動きは変えない。

- 質問を受けたら、モデルに答えさせる前に、質問の文で教材を検索する（SearchFirstModel）。
  前の会話に続く質問は、単独で通じる文に書き直してから検索する
- 本文から思考の文と、回答を囲むタグを取り除く（TextFilteredClient）

Quri 自身についての質問に答えるための説明（ABOUT_QURI_INSTRUCTIONS）も、ここに置く。
"""

import logging
import re
import unicodedata
from collections.abc import AsyncGenerator, Iterable, Iterator, Sequence
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    TextPart,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models import ModelRequestParameters, StreamedResponse
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from src.infrastructure.answer_tags import AnswerTagFilter
from src.infrastructure.prepared_response import PreparedResponse
from src.infrastructure.question_rewrite import rewrite_follow_up
from src.infrastructure.side_question import TEMPORARY_ERRORS, try_later_reply

logger = logging.getLogger(__name__)

# Quri 自身についての質問は、教材を検索しても答えが見つからないことがある。実際にある機能だけを書く
ABOUT_QURI_INSTRUCTIONS = (
    "About yourself: you are the AI chat of Quri（キューリ）, a learning support app for a course. "
    "What you can do: students type a question in the chat; you search the course materials, "
    "answer based on them, and the app shows the materials you used as sources below the answer. "
    "Students can limit a question to a whole course or to one lecture, and can ask follow-up "
    "questions in the same conversation.\n"
    "When the student asks about you or about how to use this app (e.g. who you are, what you can "
    "do, how to use this), answer from this description, briefly and in the student's language. "
    "In that case, do not say that the course materials do not confirm it, and do not claim any "
    "feature that is not described here."
)

# 漢字、カタカナ、英数字の、それぞれ 2 文字以上のまとまり
_KEYWORD = re.compile(r"[一-龥々]{2,}|[ァ-ヴー]{2,}|[A-Za-z0-9][A-Za-z0-9.+#_-]+")


def extract_keywords(question: str) -> str:
    """質問の文から、キーワード検索に渡す語を取り出して空白で区切る。

    キーワード検索は空白で語を区切るので、日本語の文をそのまま渡すと、文全体が 1 語になって見つからない。
    """
    words = _KEYWORD.findall(unicodedata.normalize("NFKC", question))
    return " ".join(dict.fromkeys(words))


class SearchFirstModel(WrapperModel):
    """質問への最初の応答を、教材の検索の呼び出しに置き換える。

    検索そのものはモデルが選んだときと同じ経路で動くので、画面の表示、出典、記録、失敗の扱いも同じになる。
    検索の結果を見たモデルは、足りなければ自分で検索を重ねられる。
    """

    @asynccontextmanager
    async def request_stream(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
        run_context: RunContext[Any] | None = None,
    ) -> AsyncGenerator[StreamedResponse]:
        parts = await self._parts_before_answer(messages, model_request_parameters, run_context)
        if parts:
            yield PreparedResponse(
                model_request_parameters=model_request_parameters,
                parts=parts,
                name=self.model_name,
                system=self.system,
            )
            return
        async with super().request_stream(
            messages, model_settings, model_request_parameters, run_context
        ) as response:
            yield response

    async def _parts_before_answer(
        self,
        messages: list[ModelMessage],
        parameters: ModelRequestParameters,
        run_context: RunContext[Any] | None,
    ) -> Sequence[TextPart | ToolCallPart]:
        """最後のメッセージが質問なら、教材の検索の呼び出しを返す。

        質問を書き直せなかったときは、関係のない教材で答えさせないよう、待って質問し直す案内を返す。
        """
        question = _latest_question(messages)
        if question is None:
            return []
        try:
            search_text = await rewrite_follow_up(
                self.wrapped, question, messages[:-1], run_context
            )
        except TEMPORARY_ERRORS:
            logger.exception("質問を書き直せなかったので、待って質問し直すことを案内する")
            return [TextPart(try_later_reply(question))]
        return _search_calls(search_text, parameters)


def _search_calls(question: str, parameters: ModelRequestParameters) -> list[ToolCallPart]:
    """使える検索ツールの呼び出しを返す"""
    queries = {"keyword_search": extract_keywords(question), "vector_search": question.strip()}
    available = {tool.name for tool in parameters.function_tools}
    return [
        ToolCallPart(name, {"query": query}, tool_call_id=f"search-{uuid4().hex}")
        for name, query in queries.items()
        if query and name in available
    ]


def _latest_question(messages: list[ModelMessage]) -> str | None:
    if not messages or not isinstance(messages[-1], ModelRequest):
        return None
    for part in messages[-1].parts:
        if isinstance(part, UserPromptPart) and isinstance(part.content, str):
            return part.content
    return None


_THINKING_START = "<thinking>"
_THINKING_END = "</thinking>"
_CODE_FENCE = "```"


class ThinkingTextFilter:
    """行の先頭から始まる思考の文を、文字が流れてくる順に取り除く。

    文の途中やコードの例の中の <thinking> は、プロンプトの書き方の説明などで本文に書かれたものとして残す。
    閉じられなかった思考の文は、画面に出さずに捨てる。
    """

    def __init__(self) -> None:
        self._pending = ""
        self._at_line_head = True
        self._thinking = False
        self._in_code = False
        # 思考の文を取り除いた直後は、その後ろの空白と改行も取り除く
        self._skip_blank = False
        self._has_answer = False

    def feed(self, text: str) -> str:
        self._pending += text
        output: list[str] = []
        while self._pending:
            if self._thinking:
                _, end, rest = self._pending.partition(_THINKING_END)
                if not end:
                    break
                self._pending = rest
                self._thinking = False
                self._skip_blank = True
            elif self._at_line_head:
                head = self._pending.lstrip()
                if not self._in_code and head.startswith(_THINKING_START):
                    if self._has_answer:
                        output.append(self._take_blank(head))
                    self._pending = head[len(_THINKING_START) :]
                    self._thinking = True
                    continue
                if _CODE_FENCE.startswith(head) or (
                    not self._in_code and _THINKING_START.startswith(head)
                ):
                    break  # 続きが届くまで、本文かどうか分からない
                if head.startswith(_CODE_FENCE):
                    self._in_code = not self._in_code
                output.append(self._take_blank(head))
                self._at_line_head = False
                self._has_answer = True
            else:
                line, newline, rest = self._pending.partition("\n")
                output.append(line + newline)
                self._pending = rest
                self._at_line_head = bool(newline)
        return "".join(output)

    def finish(self) -> str:
        """文字の流れの終わりに、判断を待っていた文字を返す"""
        if self._thinking:
            return ""
        head = self._pending.lstrip()
        return self._take_blank(head) + head

    def _take_blank(self, head: str) -> str:
        """行の先頭の空白と改行を取り出す。思考の文の直後なら捨てる"""
        blank = "" if self._skip_blank else self._pending[: len(self._pending) - len(head)]
        self._pending = head
        self._skip_blank = False
        return blank


class _TextFilter:
    """思考の文を取り除いた後の本文から、回答を囲むタグを取り除く"""

    def __init__(self) -> None:
        self._thinking = ThinkingTextFilter()
        self._tags = AnswerTagFilter()

    def feed(self, text: str) -> str:
        return self._tags.feed(self._thinking.feed(text))

    def finish(self) -> str:
        return self._tags.feed(self._thinking.finish()) + self._tags.finish()


class _TextFilteredStream:
    """converse_stream の event stream から、思考の文と回答を囲むタグを取り除く"""

    def __init__(self, stream: Any):
        self._stream = stream

    def close(self) -> None:
        self._stream.close()

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return self._events(self._stream)

    @staticmethod
    def _events(stream: Iterable[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        filters: dict[int, _TextFilter] = {}
        for event in stream:
            block = event.get("contentBlockDelta")
            if block is not None and "text" in block["delta"]:
                index = block["contentBlockIndex"]
                text = filters.setdefault(index, _TextFilter()).feed(block["delta"]["text"])
                if text:
                    yield _text_delta(index, text)
                continue
            stop = event.get("contentBlockStop")
            if stop is not None and (text_filter := filters.pop(stop["contentBlockIndex"], None)):
                rest = text_filter.finish()
                if rest:
                    yield _text_delta(stop["contentBlockIndex"], rest)
            yield event


def _text_delta(index: int, text: str) -> dict[str, Any]:
    return {"contentBlockDelta": {"contentBlockIndex": index, "delta": {"text": text}}}


class TextFilteredClient:
    """converse_stream の本文を整える bedrock-runtime のクライアント。ほかはそのまま渡す"""

    def __init__(self, client: Any):
        self._client = client

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    def converse_stream(self, **params: Any) -> dict[str, Any]:
        response = self._client.converse_stream(**params)
        return {**response, "stream": _TextFilteredStream(response["stream"])}
