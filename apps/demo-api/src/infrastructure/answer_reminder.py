"""検索結果の直後に、今答える質問と答え方を書き添える

Nova は、長い検索結果の前にある指示や質問に従わず、聞かれたことに答えなかったり、英語の質問に日本語で
答えたりする。同じことを、答える直前にもう一度読ませる。書き添えた文は、画面にも会話の履歴にも残らない。
"""

from dataclasses import replace

from pydantic_ai.messages import ModelMessage, ModelRequest, UserPromptPart

from src.infrastructure.side_question import is_japanese


def remind_material_question(
    messages: list[ModelMessage], asked: str, question: str
) -> list[ModelMessage]:
    """教材への質問に、検索結果を使って答えさせる。

    Args:
        asked: 利用者が書いた質問。答える言語を決めるのに使う
        question: 単独で通じるように書き直した質問
    """
    return _append(
        messages,
        "Now answer this question, using the search results above: "
        f"<question>{question}</question>\n"
        "- In the first sentence, answer it directly.\n"
        "- Then explain the answer so that a student can understand it: give the reasons, steps, "
        "numbers, or examples that the search results contain, and cover every part of the "
        "question.\n"
        "- Write references such as [S1] after each sentence or list item that is based on a "
        "search result.\n"
        f"- Write the whole answer in {_language(asked)}. Do not write XML tags such as <answer>.",
    )


def remind_other_message(messages: list[ModelMessage], asked: str) -> list[ModelMessage]:
    """お礼、言い直しの依頼、Quri 自身についての質問に、検索結果を使わずに応えさせる"""
    return _append(
        messages,
        "The student's latest message is not a question about the course materials: "
        f"<message>{asked}</message>\n"
        "Ignore the search results above and write no references. Respond only to this message:\n"
        "- If it asks to shorten, rephrase, or translate your previous answer, output your "
        "previous answer changed in that way.\n"
        "- If it is about you or this app, answer from the description of yourself in your "
        "instructions.\n"
        "- If it is thanks, a greeting, or an acknowledgement, reply in one short sentence.\n"
        f"Write in {_language(asked)}, unless the message asks for another language. "
        "Do not write XML tags.",
    )


def _language(asked: str) -> str:
    return "Japanese" if is_japanese(asked) else "English"


def _append(messages: list[ModelMessage], text: str) -> list[ModelMessage]:
    """最後の要求（検索結果）の末尾に文を足した、新しいメッセージの列を返す"""
    *earlier, last = messages
    if not isinstance(last, ModelRequest):
        raise TypeError("検索結果の直後にだけ書き添えられる")
    return [*earlier, replace(last, parts=[*last.parts, UserPromptPart(text)])]
