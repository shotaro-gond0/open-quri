"""前の会話に続く質問を、教材を検索できるように、単独で通じる質問に書き直す

「それはなぜ？」のような質問は、その文だけでは何の話か分からず、必要な教材が見つからない。
書き直した文は、検索と答えの有無の見分けに使い、検索結果の直後に書き添えてモデルにも渡す（answer_reminder）。
画面と会話の履歴の質問は変えない。
"""

import asyncio
import re
from collections.abc import Sequence
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)
from pydantic_ai.models import Model

from src.infrastructure.side_question import ask_side_question, is_japanese

# 1 回で両方を尋ねると、書き直しすぎるか、必要な書き直しをしなくなるので、別々に尋ねる
NEEDS_CONVERSATION_INSTRUCTIONS = (
    "You classify a student's latest message in a chat about a course. Do not answer it.\n"
    "Reply YES if it is a question or request about the course content that cannot be understood "
    "without the conversation, because it uses words such as 'it', 'that', 'the latter', "
    "'the two', 'the first thing I asked', or leaves out what it is about.\n"
    "Reply NO in any other case: it names what it asks about and can be understood on its own; it "
    "is thanks, a greeting, or an acknowledgement; it asks to shorten, rephrase, or translate the "
    "previous answer; or it is about the chat assistant itself.\n"
    "Reply with exactly one word: YES or NO."
)
REWRITE_INSTRUCTIONS = (
    "You prepare a student's latest message for a course-material search. The search sees only "
    "the text you output, not the conversation. Do not answer the message.\n"
    "- If the message refers to something in the conversation (for example 'it', 'why is that?', "
    "'the latter', 'the first thing I asked', or an omitted subject), rewrite it as one complete "
    "question that names the specific thing it refers to.\n"
    "- Without an explicit reference to an earlier topic, it refers to the most recent exchange.\n"
    "- In any other case, output the message unchanged, character for character. This includes a "
    "question that is already understandable on its own, thanks or a greeting, a request to "
    "shorten, rephrase, or translate the previous answer, and a question about the chat assistant "
    "itself.\n"
    "- Keep the language of the message. Do not add facts, answers, or conditions that the "
    "student did not ask about.\n"
    "Output only the resulting message."
)
# 「最初に聞いた件は」のように、直前の 1 往復だけでは何の話か分からない質問がある
_EXCHANGES = 3
_TAG = re.compile(r"</?(?:message|output)>")


async def rewrite_follow_up(
    model: Model,
    question: str,
    earlier: Sequence[ModelMessage],
    run_context: RunContext[Any] | None,
) -> str:
    """earlier（今回の質問より前の会話）に続く質問なら書き直し、そうでなければ元の質問を返す"""
    exchanges = _exchanges(earlier)[-_EXCHANGES:]
    if not exchanges:
        return question
    conversation = "\n".join(
        f"<student>{asked}</student>\n<assistant>{answer}</assistant>"
        for asked, answer in exchanges
    )
    content = (
        f"<conversation>\n{conversation}\n</conversation>\n\n<message>\n{question}\n</message>"
    )
    language = (
        ""
        if is_japanese(question)
        else "\n\nThe message is not in Japanese. Do not write in Japanese."
    )
    needed, rewritten = await asyncio.gather(
        ask_side_question(
            model, NEEDS_CONVERSATION_INSTRUCTIONS, content, max_tokens=5, run_context=run_context
        ),
        ask_side_question(
            model, REWRITE_INSTRUCTIONS, content + language, max_tokens=300, run_context=run_context
        ),
    )
    rewritten = _TAG.sub("", rewritten).strip()
    if _letters(needed).upper() != "YES" or not rewritten:
        return question
    # 句読点が変わるだけでも見分けの結果が変わることがあるので、記号だけの違いなら元の文を使う
    return question if _letters(rewritten) == _letters(question) else rewritten


def _letters(text: str) -> str:
    return re.sub(r"\W", "", text)


def _exchanges(messages: Sequence[ModelMessage]) -> list[tuple[str, str]]:
    """会話を、質問と回答の組にする"""
    exchanges: list[tuple[str, str]] = []
    for message in messages:
        if isinstance(message, ModelRequest):
            exchanges += [
                (p.content, "")
                for p in message.parts
                if isinstance(p, UserPromptPart) and isinstance(p.content, str)
            ]
        elif isinstance(message, ModelResponse) and exchanges:
            asked, answer = exchanges[-1]
            text = "".join(p.content for p in message.parts if isinstance(p, TextPart))
            exchanges[-1] = (asked, answer + text)
    return exchanges
