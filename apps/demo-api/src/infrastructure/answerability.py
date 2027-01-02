"""検索した教材に質問の答えがあるかを、答える前に見分ける

Nova は、教材に答えがなくても、そう伝えるよう指示しただけでは、関係の薄い教材を根拠のように示して答える。
そこで、答えの有無だけを別に尋ね、どの聞き方でも「ない」となったときは、モデルに答えさせずに決まった文を返す。
答えがある質問を断らないことを優先し、応答を読み取れない場合は「ある」とみなす。
見分けの呼び出しに失敗した場合は、確かめられていない内容を答えさせないよう、待って質問し直すことを案内する。
モデルに答えさせるときは、見分けの結果に合わせて、検索結果の直後に答え方を書き添える（answer_reminder）。
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import ModelRequestParameters, StreamedResponse
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings
from quri_chat_core.retriever import SEARCH_ERROR_MESSAGE

from src.infrastructure.answer_reminder import remind_material_question, remind_other_message
from src.infrastructure.prepared_response import PreparedResponse
from src.infrastructure.side_question import (
    TEMPORARY_ERRORS,
    ask_side_question,
    is_japanese,
    try_later_reply,
)

logger = logging.getLogger(__name__)

_ANSWER_CHECK = (
    "You check whether course materials contain the answer to a student's question. Do not answer "
    "the question. Use only the materials, never your own knowledge. Materials that share a word "
    "or a broad topic with the question but do not explain the specific thing asked about do not "
    "contain the answer. If the question names a specific term or method and the materials never "
    "explain it, the materials do not contain the answer.\n"
)
HAS_ANSWER_INSTRUCTIONS = (
    f"{_ANSWER_CHECK}Reply with exactly one word: YES if the materials contain the answer, "
    "NO if they do not."
)
QUOTE_ANSWER_INSTRUCTIONS = (
    f"{_ANSWER_CHECK}Reply with one JSON object only: "
    '{"asked": "<the specific thing the question asks about, in a few words>", '
    '"quote": "<one sentence copied verbatim from the materials that directly answers it, or an '
    'empty string if there is none>", "answerable": true or false}. Set answerable to true only '
    "if the quote is about the specific thing asked and answers the question."
)
# お礼や言い直しの依頼、Quri 自身についての質問、前の会話に頼る質問は、教材に答えがなくても断らない
MATERIAL_QUESTION_INSTRUCTIONS = (
    "You classify a message that a student typed into the chat of Quri, a learning support app "
    "for a course. Do not answer the message.\n"
    "Reply YES if the message, read on its own, asks for specific information or an explanation "
    "that one would look up in course materials or course documents (concepts, methods, tools, "
    "schedules, rules, and so on).\n"
    "Reply NO in any other case: a greeting or thanks; a request to shorten, rephrase, translate, "
    "or continue the previous answer; a question about the chat assistant itself or how to use "
    "this app; or a question that cannot be understood without the earlier conversation "
    "(e.g. it only says 'why is that?' or 'tell me more').\n"
    "Reply with exactly one word: YES or NO."
)

_NOT_CONFIRMED_JA = (
    "入力された内容は、教材で答えが確認できる質問ではありませんでした。"
    "検索した教材の中に、この質問の答えになる記述を見つけられませんでした。"
    "言葉を変えて質問すると、見つかることがあります。"
)
_NOT_CONFIRMED_EN = (
    "What you entered was not a question whose answer can be confirmed in the course materials. "
    "I searched them but did not find a passage that answers your question. "
    "Rephrasing the question may help."
)
_SOURCE_START = re.compile(r"^(?=\[quri:source:S\d+\]$)", re.MULTILINE)
_CHECK_MAX_TOKENS = 400


def is_no(reply: str) -> bool:
    return re.sub(r"\W", "", reply).upper() == "NO"


def lacks_quote(reply: str) -> bool:
    found = re.search(r"\{.*\}", reply, re.DOTALL)
    if found is None:
        return False
    try:
        return json.loads(found.group(), strict=False).get("answerable") is False
    except ValueError:
        return False


@dataclass(frozen=True)
class _SearchedQuestion:
    asked: str
    """利用者が書いた質問"""
    question: str
    """検索に使った質問。前の会話に続く質問は、単独で通じるように書き直されている"""
    materials: str


@dataclass(frozen=True)
class _Verdict:
    is_material_question: bool
    may_have_answer: bool
    """2 つの聞き方のどちらかで、答えが「ない」とは言い切れなかった"""

    @property
    def lacks_answer(self) -> bool:
        return self.is_material_question and not self.may_have_answer

    @property
    def is_other_message(self) -> bool:
        """お礼や言い直しの依頼、Quri 自身についての質問。

        教材への質問が「教材への質問ではない」と判定されることがある。検索結果を無視させると答えられなくなるので、
        答えがありそうなら含めない。
        """
        return not self.is_material_question and not self.may_have_answer


class AnswerabilityCheckedModel(WrapperModel):
    """質問で教材を検索した直後に答えの有無を見分け、ないときは決まった文を返す"""

    @asynccontextmanager
    async def request_stream(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
        run_context: RunContext[Any] | None = None,
    ) -> AsyncGenerator[StreamedResponse]:
        searched = _searched_question(messages)
        if searched is not None:
            prepared = await self._prepare(messages, searched, run_context)
            if isinstance(prepared, str):
                yield PreparedResponse(
                    model_request_parameters=model_request_parameters,
                    parts=[TextPart(prepared)],
                    name=self.model_name,
                    system=self.system,
                )
                return
            messages = prepared
        async with super().request_stream(
            messages, model_settings, model_request_parameters, run_context
        ) as response:
            yield response

    async def _prepare(
        self,
        messages: list[ModelMessage],
        searched: _SearchedQuestion,
        run_context: RunContext[Any] | None,
    ) -> str | list[ModelMessage]:
        """モデルに答えさせずに返す文か、答えさせるときにモデルへ渡すメッセージ"""
        try:
            verdict = await self._check(searched, run_context)
        except TEMPORARY_ERRORS:
            logger.exception("答えの有無を見分けられなかったので、待って質問し直すことを案内する")
            return try_later_reply(searched.asked)
        if verdict.lacks_answer:
            return _NOT_CONFIRMED_JA if is_japanese(searched.asked) else _NOT_CONFIRMED_EN
        if verdict.is_other_message:
            return remind_other_message(messages, searched.asked)
        return remind_material_question(messages, searched.asked, searched.question)

    async def _check(
        self, searched: _SearchedQuestion, run_context: RunContext[Any] | None
    ) -> _Verdict:
        with_materials = (
            f"<materials>\n{searched.materials}\n</materials>\n\n"
            f"<question>\n{searched.question}\n</question>"
        )
        is_material_question, has_answer, quote = await asyncio.gather(
            self._ask(MATERIAL_QUESTION_INSTRUCTIONS, searched.question, run_context),
            self._ask(HAS_ANSWER_INSTRUCTIONS, with_materials, run_context),
            self._ask(QUOTE_ANSWER_INSTRUCTIONS, with_materials, run_context),
        )
        is_material, no_answer, no_quote = (
            not is_no(is_material_question),
            is_no(has_answer),
            lacks_quote(quote),
        )
        # 質問や教材の文をログに残さないよう、判定だけを記録する
        logger.info(
            "答えの有無の見分け: 教材への質問=%s, 答えなし=%s, 引用なし=%s",
            is_material,
            no_answer,
            no_quote,
        )
        return _Verdict(
            is_material_question=is_material, may_have_answer=not (no_answer and no_quote)
        )

    async def _ask(
        self, instructions: str, content: str, run_context: RunContext[Any] | None
    ) -> str:
        return await ask_side_question(
            self.wrapped,
            instructions,
            content,
            max_tokens=_CHECK_MAX_TOKENS,
            run_context=run_context,
        )


def _searched_question(messages: list[ModelMessage]) -> _SearchedQuestion | None:
    """質問の直後の検索の結果だけが届いたところなら、質問と検索した教材を返す"""
    if len(messages) < 3:
        return None
    first, call, searched = messages[-3:]
    asked = _question(first)
    if asked is None or not isinstance(searched, ModelRequest):
        return None
    results = [p.content for p in searched.parts if isinstance(p, ToolReturnPart)]
    texts = [r for r in results if isinstance(r, str)]
    # 検索に失敗したときは「教材では確かめられない」と言えない。モデルが、参照できなかったと伝える
    if not texts or SEARCH_ERROR_MESSAGE in texts:
        return None
    # 2 つの検索で同じ教材が見つかると、同じ出典番号の同じ本文が並ぶので、1 つにまとめる
    blocks = (b.strip() for text in texts for b in _SOURCE_START.split(text))
    return _SearchedQuestion(
        asked=asked,
        question=_searched_text(call) or asked,
        materials="\n\n".join(dict.fromkeys(blocks)),
    )


def _searched_text(message: ModelMessage) -> str | None:
    """SearchFirstModel が意味の検索に渡した質問"""
    if not isinstance(message, ModelResponse):
        return None
    return next(
        (
            p.args_as_dict().get("query")
            for p in message.parts
            if isinstance(p, ToolCallPart) and p.tool_name == "vector_search"
        ),
        None,
    )


def _question(message: ModelMessage) -> str | None:
    if not isinstance(message, ModelRequest):
        return None
    return next(
        (
            p.content
            for p in message.parts
            if isinstance(p, UserPromptPart) and isinstance(p.content, str)
        ),
        None,
    )
