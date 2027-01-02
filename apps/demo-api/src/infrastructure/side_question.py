"""回答を作る前に、同じモデルへ短い質問をする（答えの有無の見分け、質問の書き直し）

一時的な失敗は待ってやり直す。それでも失敗したら、呼び出し側は try_later_reply の文を返し、
確かめられていない内容をモデルに答えさせない。
"""

import asyncio
import logging
import re
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.exceptions import (
    ModelConnectionError,
    ModelRateLimitError,
    ModelServerError,
    ModelUnavailableError,
)
from pydantic_ai.messages import ModelRequest, SystemPromptPart, UserPromptPart
from pydantic_ai.models import Model, ModelRequestParameters
from pydantic_ai.settings import ModelSettings

logger = logging.getLogger(__name__)

# 待てば直る見込みがある失敗。認証や設定の誤りは含めず、そのままエラーとして伝える
TEMPORARY_ERRORS = (
    ModelRateLimitError,
    ModelUnavailableError,
    ModelServerError,
    ModelConnectionError,
)
# 一時的な失敗の後、やり直すまでに待つ秒数。この数だけやり直す
RETRY_WAIT_SECONDS = (1.0, 2.0)

_TRY_LATER_JA = "ただいま確認できません。少し待ってから、もう一度質問してください。"
_TRY_LATER_EN = "I cannot check the course materials right now. Please wait a moment and ask again."
_JAPANESE = re.compile(r"[ぁ-んァ-ヴ一-龥]")


def is_japanese(text: str) -> bool:
    return _JAPANESE.search(text) is not None


def try_later_reply(question: str) -> str:
    return _TRY_LATER_JA if is_japanese(question) else _TRY_LATER_EN


async def ask_side_question(
    model: Model,
    instructions: str,
    content: str,
    *,
    max_tokens: int,
    run_context: RunContext[Any] | None,
) -> str:
    """モデルに尋ねて応答の文を返す。

    Raises:
        ModelAPIError: やり直しても失敗した場合（TEMPORARY_ERRORS）か、待っても直らない失敗の場合
    """

    async def ask() -> str:
        response = await model.request(
            [ModelRequest(parts=[SystemPromptPart(instructions), UserPromptPart(content)])],
            ModelSettings(temperature=0, max_tokens=max_tokens),
            ModelRequestParameters(),
        )
        if run_context is not None:
            # ここで使ったトークンも、この回答の使用量に含める
            run_context.usage.incr(response.usage)
        return response.text or ""

    for wait in RETRY_WAIT_SECONDS:
        try:
            return await ask()
        except TEMPORARY_ERRORS as e:
            logger.warning("モデルの呼び出しに失敗: %s。%s 秒待つ", type(e).__name__, wait)
            await asyncio.sleep(wait)
    return await ask()
