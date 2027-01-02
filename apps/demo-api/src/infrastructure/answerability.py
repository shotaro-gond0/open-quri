"""検索した教材に質問の答えがあるかを、答える前に見分ける

Nova は、教材に答えがなくても、そう伝えるよう指示しただけでは、関係の薄い教材を根拠のように示して答える。
そこで、答えの有無だけを別の 2 つの聞き方で尋ね、どちらも「ない」となったときは、モデルに答えさせずに決まった文を返す。
片方の応答を読み取れないときは、もう片方だけで決める。両方とも読み取れないときは、答えがある質問を断らないよう
「ある」とみなす。
見分けの呼び出しに失敗した場合は、確かめられていない内容を答えさせないよう、待って質問し直すことを案内する。
モデルに答えさせるときは、見分けの結果に合わせて、検索結果の直後に答え方を書き添える（answer_reminder）。
一部だけ答えがある質問では、ない部分をモデルに書かせると推測で埋めるので、ある部分だけを答えさせ、ない部分は
決まった文で回答の最後に足す（appended_response）。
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
from src.infrastructure.appended_response import AppendedTextResponse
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
# 一部だけ答えがある質問を丸ごと断らないよう、聞かれたことを 1 つずつに分けて、それぞれの答えの有無を書かせる
PARTS_ANSWER_INSTRUCTIONS = (
    f"{_ANSWER_CHECK}First split the question into the separate things it asks for. Most questions "
    "ask for one thing; split only when it asks for clearly different pieces of information. Keep "
    'the full condition of each (for example, "the difference in AWS price between A and B", not '
    '"A and B").\n'
    'Reply with one JSON object only: {"parts": [{"asked": "<one specific thing asked for, in a '
    'few words>", "quote": "<the first 40 characters or fewer of the sentence in the materials '
    "that directly answers it, copied verbatim, or an empty string if there is "
    'none>", "answerable": true or false}]}. Set answerable to true only if the quote is about the '
    "specific thing asked and answers the question. Write Japanese characters as they are, never "
    "as \\u escapes."
)
QUOTE_ANSWER_INSTRUCTIONS = (
    f"{_ANSWER_CHECK}Reply with one JSON object only: "
    '{"asked": "<the specific thing the question asks about, in a few words>", '
    '"quote": "<one sentence copied verbatim from the materials that directly answers it, or an '
    'empty string if there is none>", "answerable": true or false}. Set answerable to true only '
    "if the quote is about the specific thing asked and answers the question."
)
# お礼や言い直しの依頼と、Quri 自身についての質問は、教材に答えがなくても断らない。AI 一般についての質問を、
# Quri 自身についての質問と取り違えないよう、区別を書く
MATERIAL_QUESTION_INSTRUCTIONS = (
    "You classify a message that a student typed into the chat of Quri, a learning support app "
    "for a course about AI engineering. Do not answer the message.\n"
    "Reply YES if the message asks for a fact or an explanation about any subject: concepts, "
    "methods, tools, products, people, numbers, history, schedules, rules, and so on. Questions "
    "about AI, LLMs, agents, chatbots, or models in general are YES, including yes/no questions "
    "and questions about how they work.\n"
    "Reply NO only if the message is a greeting, thanks, or an acknowledgement; a request to "
    "shorten, rephrase, translate, or continue the previous answer; or a question about Quri "
    "itself, that is, about you ('you', 'あなた') or how to use this app.\n"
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
_PARTLY_MISSING_JA = "次の内容については、教材で答えを確認できませんでした。"
_PARTLY_MISSING_EN = "I could not confirm the following in the course materials."
_SOURCE_START = re.compile(r"^(?=\[quri:source:S\d+\]$)", re.MULTILINE)
_CHECK_MAX_TOKENS = 400


def is_no(reply: str) -> bool:
    return re.sub(r"\W", "", reply).upper() == "NO"


def quote_has_answer(reply: str) -> bool | None:
    """QUOTE_ANSWER_INSTRUCTIONS への応答で、答えがあるとしたか。読み取れなければ None"""
    return _answerable(_json_object(reply))


def parts_have_answer(reply: str) -> bool | None:
    """PARTS_ANSWER_INSTRUCTIONS への応答で、1 つでも答えがあるとしたか。読み取れなければ None"""
    parts = _json_object(reply).get("parts")
    if not isinstance(parts, list) or not parts:
        return None
    verdicts = [_answerable(part) for part in parts]
    if True in verdicts:
        return True
    return None if None in verdicts else False


def split_partly_missing(reply: str) -> tuple[list[str], list[str]] | None:
    """PARTS_ANSWER_INSTRUCTIONS への応答から、答えがある部分と、ない部分を取り出す。

    両方があるときだけ返す。一部でも読み取れなければ、誤って「ない」と伝えないよう None にする。
    """
    parts = _json_object(reply).get("parts")
    if not isinstance(parts, list):
        return None
    found: dict[bool, list[str]] = {True: [], False: []}
    for part in parts:
        answerable = _answerable(part)
        asked = part.get("asked") if isinstance(part, dict) else None
        if answerable is None or not isinstance(asked, str) or not asked.strip():
            return None
        found[answerable].append(" ".join(asked.split()))
    return (found[True], found[False]) if found[True] and found[False] else None


def _answerable(value: object) -> bool | None:
    verdict = value.get("answerable") if isinstance(value, dict) else None
    return verdict if isinstance(verdict, bool) else None


def _json_object(reply: str) -> dict[str, Any]:
    """応答に書かれた JSON オブジェクト。読み取れなければ空"""
    found = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        return json.loads(found.group(), strict=False) if found else {}
    except ValueError:
        return {}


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
    parts_have_answer: bool | None
    """聞かれたことを分けて尋ねたとき、1 つでも答えがあるとしたか。読み取れなければ None"""
    quote_has_answer: bool | None
    """答えになる文を引用できるとしたか。読み取れなければ None"""
    partly_missing: tuple[list[str], list[str]] | None
    """一部だけ答えがあるときの、答えがある部分と、ない部分"""

    @property
    def lacks_answer(self) -> bool:
        answers = {self.parts_have_answer, self.quote_has_answer} - {None}
        return self.is_material_question and answers == {False}

    @property
    def is_other_message(self) -> bool:
        """お礼や言い直しの依頼、Quri 自身についての質問。

        教材への質問が「教材への質問ではない」と判定されることがある。検索結果を無視させると答えられなくなるので、
        引用できないとしたものだけを含める。分けて尋ねる聞き方は、お礼などにも答えがあるとするので使わない。
        """
        return not self.is_material_question and self.quote_has_answer is False


@dataclass(frozen=True)
class _Prepared:
    messages: list[ModelMessage]
    """モデルへ渡すメッセージ"""
    appended: str = ""
    """モデルの回答の最後に足す文"""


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
        appended = ""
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
            messages, appended = prepared.messages, prepared.appended
        async with super().request_stream(
            messages, model_settings, model_request_parameters, run_context
        ) as response:
            yield (
                AppendedTextResponse(model_request_parameters, response, appended)
                if appended
                else response
            )

    async def _prepare(
        self,
        messages: list[ModelMessage],
        searched: _SearchedQuestion,
        run_context: RunContext[Any] | None,
    ) -> str | _Prepared:
        """モデルに答えさせずに返す文か、答えさせるときに使うもの"""
        try:
            verdict = await self._check(searched, run_context)
        except TEMPORARY_ERRORS:
            logger.exception("答えの有無を見分けられなかったので、待って質問し直すことを案内する")
            return try_later_reply(searched.asked)
        if verdict.lacks_answer:
            return _NOT_CONFIRMED_JA if is_japanese(searched.asked) else _NOT_CONFIRMED_EN
        if verdict.is_other_message:
            return _Prepared(remind_other_message(messages, searched.asked))
        question, appended = searched.question, ""
        if verdict.is_material_question and verdict.partly_missing:
            answered, missing = verdict.partly_missing
            question = " / ".join(answered)
            appended = _partly_missing_note(searched.asked, missing)
        return _Prepared(remind_material_question(messages, searched.asked, question), appended)

    async def _check(
        self, searched: _SearchedQuestion, run_context: RunContext[Any] | None
    ) -> _Verdict:
        with_materials = (
            f"<materials>\n{searched.materials}\n</materials>\n\n"
            f"<question>\n{searched.question}\n</question>"
        )
        material_reply, parts_reply, quote_reply = await asyncio.gather(
            self._ask(MATERIAL_QUESTION_INSTRUCTIONS, searched.question, run_context),
            self._ask(PARTS_ANSWER_INSTRUCTIONS, with_materials, run_context),
            self._ask(QUOTE_ANSWER_INSTRUCTIONS, with_materials, run_context),
        )
        verdict = _Verdict(
            is_material_question=not is_no(material_reply),
            parts_have_answer=parts_have_answer(parts_reply),
            quote_has_answer=quote_has_answer(quote_reply),
            partly_missing=split_partly_missing(parts_reply),
        )
        # 質問や教材の文をログに残さないよう、判定だけを記録する
        logger.info(
            "答えの有無の見分け: 教材への質問=%s, 分けて尋ねた答え=%s, 引用=%s（None は読み取れない）",
            verdict.is_material_question,
            verdict.parts_have_answer,
            verdict.quote_has_answer,
        )
        return verdict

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


def _partly_missing_note(asked: str, missing: list[str]) -> str:
    # 質問から取り出した言葉は「〜も教えてください。」のような文のこともあるので、引用だと分かるように囲む
    if is_japanese(asked):
        lines = [_PARTLY_MISSING_JA, *(f"- 「{m}」" for m in missing)]
    else:
        lines = [_PARTLY_MISSING_EN, *(f'- "{m}"' for m in missing)]
    return "\n\n" + "\n".join(lines)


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
    blocks = (b.strip() for text in texts for b in _SOURCE_START.split(text) if b.strip())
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
