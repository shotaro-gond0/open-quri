"""LLM_PROVIDER=bedrock でのチャットのテスト

create_app が組み立てる本物のチャットエンジンを使い、Bedrock の呼び出しだけを差し替える。
モデルの判断によらず教材を検索してから答えること、教材に答えがない質問には決まった文を返すこと、
思考の文を画面に出さないことを確かめる。
"""

import json
import re
import sqlite3
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import ClientError
from httpx import ASGITransport, AsyncClient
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
from pydantic_ai.models import ModelRequestParameters
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RunUsage

from src.config import AgentSettings
from src.infrastructure import side_question
from src.infrastructure.answer_tags import AnswerTagFilter
from src.infrastructure.answerability import (
    MATERIAL_QUESTION_INSTRUCTIONS,
    PARTS_ANSWER_INSTRUCTIONS,
    QUOTE_ANSWER_INSTRUCTIONS,
    AnswerabilityCheckedModel,
    is_no,
    parts_have_answer,
    quote_has_answer,
    split_partly_missing,
)
from src.infrastructure.bedrock_chat import (
    ABOUT_QURI_INSTRUCTIONS,
    ThinkingTextFilter,
    extract_keywords,
)
from src.infrastructure.embeddings import Embedder
from src.infrastructure.llm_provider import BedrockLlmProvider
from src.infrastructure.question_rewrite import (
    NEEDS_CONVERSATION_INSTRUCTIONS,
    REWRITE_INSTRUCTIONS,
)
from src.main import create_app
from tests.conftest import FakeEmbedder, parse_sse_events

_REQUEST_TOKEN = "550e8400-e29b-41d4-a716-446655440000"


class TestExtractKeywords:
    @pytest.mark.parametrize(
        ("question", "expected"),
        [
            ("パーセプトロンとは何ですか？", "パーセプトロン"),
            ("学習率の設定が大きすぎると、どうなりますか", "学習率 設定"),
            ("Fast R-CNN と gradient descent の違いは？", "Fast R-CNN gradient descent"),
            ("ＲＡＧの評価", "RAG 評価"),
            ("それはなぜ？", ""),
        ],
    )
    def test_質問文から漢字とカタカナと英数字のまとまりを取り出す(
        self, question: str, expected: str
    ) -> None:
        assert extract_keywords(question) == expected


def _filtered(*chunks: str) -> str:
    text_filter = ThinkingTextFilter()
    return "".join(text_filter.feed(c) for c in chunks) + text_filter.finish()


class TestThinkingTextFilter:
    @pytest.mark.parametrize(
        "chunks",
        [
            ("<thinking>考え中</thinking>\n\n答えです。",),
            ("<thin", "king>考", "え中</thin", "king>", "\n", "\n答え", "です。"),
            ("\n<thinking>1</thinking>\n<thinking>2</thinking>答えです。",),
        ],
        ids=["1つで届く", "分かれて届く", "続けて2つ"],
    )
    def test_先頭の思考の文を取り除く(self, chunks: tuple[str, ...]) -> None:
        assert _filtered(*chunks) == "答えです。"

    @pytest.mark.parametrize(
        "text",
        ["答えは <thinking> タグで囲みます。", "<think", "<b>太字</b>", "  字下げ"],
    )
    def test_思考の文でなければそのまま返す(self, text: str) -> None:
        assert _filtered(*text) == text

    @pytest.mark.parametrize("size", [1, 3, 1000])
    def test_途中の行の先頭から始まる思考の文も取り除く(self, size: int) -> None:
        text = "1つ目です。\n\n<thinking>考え\n中</thinking>\n\n2つ目です。\n"
        chunks = [text[i : i + size] for i in range(0, len(text), size)]

        assert _filtered(*chunks) == "1つ目です。\n\n2つ目です。\n"

    @pytest.mark.parametrize("size", [1, 1000])
    def test_コードの例の中の_thinking_は残す(self, size: int) -> None:
        text = "例:\n```xml\n<thinking>手順</thinking>\n```\n以上です。"
        chunks = [text[i : i + size] for i in range(0, len(text), size)]

        assert _filtered(*chunks) == text

    def test_閉じられなかった思考の文は出さない(self) -> None:
        assert _filtered("<thinking>考え中") == ""


class TestAnswerTagFilter:
    """回答全体を囲むタグだけを取り除き、説明の中のタグは残す"""

    @pytest.mark.parametrize("size", [1, 4, 1000])
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("<answer>答えです。</answer>", "答えです。"),
            ("\n<answer>\n答えです。", "答えです。"),
            ("<answer>答え</answer>\n\n説明です。", "答え\n\n説明です。"),
            ("<question>質問ですか</question>\n答えです。", "答えです。"),
            ("<question>質問</question>\n<answer>答え</answer>", "答え"),
            ("<question>閉じない文", "閉じない文"),
            ("出力は <answer> と </answer> で囲みます。", None),
            ("</answer> で閉じます。", None),
            ("<answer>例は `<answer>x</b>` です", "例は `<answer>x</b>` です"),
            ("  字下げ", None),
            ("<ans", None),
            ("<b>太字</b>", None),
        ],
    )
    def test_回答を囲むタグと質問の写しを取り除く(
        self, text: str, expected: str | None, size: int
    ) -> None:
        tag_filter = AnswerTagFilter()
        chunks = [text[i : i + size] for i in range(0, len(text), size)]

        output = "".join(tag_filter.feed(c) for c in chunks) + tag_filter.finish()

        assert output == (text if expected is None else expected)


def _text_turn(*texts: str) -> list[dict[str, Any]]:
    return [
        {"messageStart": {"role": "assistant"}},
        *({"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": t}}} for t in texts),
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"messageStop": {"stopReason": "end_turn"}},
        {"metadata": {"usage": {"inputTokens": 10, "outputTokens": 5, "totalTokens": 15}}},
    ]


class _FakeEventStream:
    def __init__(self, events: list[dict[str, Any]]):
        self._events = events

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return iter(self._events)

    def close(self) -> None:
        pass


class _FailingEmbedder(FakeEmbedder):
    async def embed(self, text: str) -> list[float]:  # noqa: ARG002
        raise RuntimeError("埋め込みの API が使えません")


_Checks = dict[str, str | Exception | list[str | Exception]]


def _parts(*answerable: bool) -> str:
    return json.dumps(
        {"parts": [{"asked": "尋ねたこと", "quote": "", "answerable": a} for a in answerable]}
    )


_HAS_ANSWER: _Checks = {
    MATERIAL_QUESTION_INSTRUCTIONS: "YES",
    PARTS_ANSWER_INSTRUCTIONS: _parts(True),
    QUOTE_ANSWER_INSTRUCTIONS: '{"asked": "定義", "quote": "本文", "answerable": true}',
    NEEDS_CONVERSATION_INSTRUCTIONS: "NO",
    REWRITE_INSTRUCTIONS: "",
}
_NO_ANSWER: _Checks = {
    MATERIAL_QUESTION_INSTRUCTIONS: "YES",
    PARTS_ANSWER_INSTRUCTIONS: _parts(False),
    QUOTE_ANSWER_INSTRUCTIONS: '{"asked": "定義", "quote": "", "answerable": false}',
}


def _bedrock_error(code: str, status: int) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": "失敗"},
            "ResponseMetadata": {"HTTPStatusCode": status},
        },  # type: ignore[arg-type]
        "Converse",
    )


class _FakeBedrockProvider(BedrockLlmProvider):
    """Bedrock の呼び出しと埋め込みだけを差し替えた BedrockLlmProvider

    checks は、答えの有無を見分ける呼び出しへの応答。例外を渡すと、その呼び出しを失敗させる。
    リストを渡すと、呼ばれるたびに前から順に使う。
    """

    def __init__(
        self,
        turns: list[list[dict[str, Any]]],
        embedder: Embedder,
        checks: _Checks | None = None,
    ):
        session = boto3.Session(
            aws_access_key_id="fake", aws_secret_access_key="fake", region_name="us-east-1"
        )
        super().__init__(session, "titan")
        self.requests: list[dict[str, Any]] = []
        self._turns = turns
        self._embedder = embedder
        self.check_requests: list[dict[str, Any]] = []
        self._checks = _HAS_ANSWER | (checks or {})
        self._client.converse_stream = self._converse_stream
        self._client.converse = self._converse

    def _converse_stream(self, **params: Any) -> dict[str, Any]:
        self.requests.append(params)
        return {
            "stream": _FakeEventStream(self._turns.pop(0)),
            "ResponseMetadata": {"RequestId": "fake-request"},
        }

    def _converse(self, **params: Any) -> dict[str, Any]:
        self.check_requests.append(params)
        reply = self._checks[params["system"][0]["text"]]
        if isinstance(reply, list):
            reply = reply.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": reply}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 100, "outputTokens": 1, "totalTokens": 101},
            "ResponseMetadata": {"RequestId": "fake-request"},
        }

    def create_embedder(self) -> Embedder:
        return self._embedder


@pytest.fixture
async def post_chat(index_conn: sqlite3.Connection, tmp_path: Path) -> AsyncIterator[Any]:
    async def post(provider: _FakeBedrockProvider, *messages: str) -> list[dict]:
        """messages を同じスレッドに順に送り、最後の応答のイベントを返す"""
        settings = AgentSettings(
            llm_provider="bedrock",
            answer_agent_model_name="amazon.nova-lite-v1:0",
            chat_db_path=str(tmp_path / "chat.sqlite"),
            materials_dir=str(tmp_path / "materials"),
            # .env で有効にしていても、開発者の手元のトレースに書き込まない
            quri_trace=False,
        )
        app = create_app(settings, index_conn=index_conn, llm_provider=provider)
        body: dict[str, Any] = {"request_token": _REQUEST_TOKEN}
        events: list[dict] = []
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            for message in messages:
                response = await client.post("/v1/chat", json={**body, "message": message})
                assert response.status_code == 200
                events = parse_sse_events(response.text)
                thread = next(e for e in events if e["type"] == "data-thread")
                body["thread_id"] = thread["data"]["threadId"]
        return events

    yield post


def _answer(events: list[dict]) -> str:
    return "".join(e["delta"] for e in events if e["type"] == "text-delta")


class TestBedrockChat:
    async def test_モデルが検索を選ばなくても両方の検索の結果を渡してから答えさせる(
        self, post_chat: Any
    ) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("<thinking>", "考え", "</thinking>", "\n答え", "です[", "S1]。")],
            FakeEmbedder(),
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        # 1 回目の Bedrock への要求に、もう検索の結果が入っている
        first = provider.requests[0]["messages"]
        calls = [c["toolUse"] for m in first for c in m["content"] if "toolUse" in c]
        assert [(c["name"], c["input"]) for c in calls] == [
            ("keyword_search", {"query": "パーセプトロン"}),
            ("vector_search", {"query": "パーセプトロンとは何ですか"}),
        ]
        results = [str(c) for m in first for c in m["content"] if "toolResult" in c]
        assert len(results) == 2
        assert all("最も単純なニューラルネットワーク" in r for r in results)
        # 思考の文は出さず、本文の参照番号から出典を示す
        assert _answer(events) == "答えです。"
        assert "thinking" not in str(events)
        assert "NN 講義ノート" in str([e for e in events if "source" in e["type"]])

    async def test_回答を囲むタグを画面に出さない(self, post_chat: Any) -> None:
        turn = _text_turn("<thinking>考え</thinking>\n<ans", "wer>答えです。</answer>")
        provider = _FakeBedrockProvider([turn], FakeEmbedder())

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        assert _answer(events) == "答えです。"

    async def test_モデルの知識だけでは答えないよう指示する(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("答え")], FakeEmbedder())

        await post_chat(provider, "パーセプトロンとは何ですか")

        system = "".join(block.get("text", "") for block in provider.requests[0]["system"])
        assert "must come from the search results" in system
        assert "answer using general knowledge" not in system

    async def test_語を取り出せない質問では意味の検索だけをする(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("答えです。")], FakeEmbedder())

        await post_chat(provider, "それはなぜ？")

        first = provider.requests[0]["messages"]
        names = [c["toolUse"]["name"] for m in first for c in m["content"] if "toolUse" in c]
        assert names == ["vector_search"]

    async def test_Quri_自身についての質問に答えるための説明を渡す(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("Quri です。")], FakeEmbedder())

        await post_chat(provider, "あなたは誰ですか")

        system = "".join(block.get("text", "") for block in provider.requests[0]["system"])
        assert ABOUT_QURI_INSTRUCTIONS in system

    async def test_検索に失敗したらエラーをモデルに伝える(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("参照できません。")], _FailingEmbedder())

        await post_chat(provider, "それはなぜ？")

        assert "教材検索でエラーが発生しました" in str(provider.requests[0]["messages"])


class TestReadReply:
    @pytest.mark.parametrize(
        ("reply", "expected"),
        [("NO", True), (" no.\n", True), ("YES", False), ("NO, because", False), ("", False)],
    )
    def test_NO_だけの応答を答えなしと読む(self, reply: str, expected: bool) -> None:
        assert is_no(reply) is expected

    @pytest.mark.parametrize(
        ("reply", "expected"),
        [
            ('{"quote": "本文", "answerable": true}', True),
            ('{"quote": "", "answerable": false}', False),
            ('```json\n{"quote": "", "answerable": false}\n```', False),
            ('{"quote": "途中で切れた', None),
            ('{"quote": ""}', None),
            ('{"answerable": "false"}', None),
            ("答えはありません", None),
        ],
    )
    def test_引用の応答から答えの有無を読み_読み取れなければ_None_にする(
        self, reply: str, expected: bool | None
    ) -> None:
        assert quote_has_answer(reply) is expected

    @pytest.mark.parametrize(
        ("reply", "expected"),
        [
            (_parts(True), True),
            (_parts(False, True), True),
            (_parts(False, False), False),
            (f"```json\n{_parts(False)}\n```", False),
            ('{"parts": [{"answerable": true}, {"asked": "a"}]}', True),
            ('{"parts": [{"answerable": false}, {"asked": "a"}]}', None),
            ('{"parts": []}', None),
            ('{"parts": [{"asked": "a"}]}', None),
            ('{"parts": ["a"]}', None),
            ('{"parts": null}', None),
            ('{"answerable": false}', None),
            ('{"parts": [{"asked": "途中で切れた', None),
        ],
    )
    def test_分けて尋ねた応答は_1_つでも答えがあればありと読む(
        self, reply: str, expected: bool | None
    ) -> None:
        assert parts_have_answer(reply) is expected


class TestAnswerability:
    """検索した教材に答えがない質問には、モデルに答えさせず、決まった文を返す"""

    async def test_教材に答えがなければ決まった文だけを返し出典を付けない(
        self, post_chat: Any
    ) -> None:
        provider = _FakeBedrockProvider([], FakeEmbedder(), _NO_ANSWER)

        events = await post_chat(provider, "パーセプトロンの特許は誰が持っていますか")

        assert _answer(events).startswith(
            "入力された内容は、教材で答えが確認できる質問ではありませんでした。"
        )
        assert provider.requests == []
        assert [e for e in events if "source" in e["type"]] == []
        assert events[-1]["type"] == "finish"

    async def test_日本語でない質問には英語の決まった文を返す(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([], FakeEmbedder(), _NO_ANSWER)

        events = await post_chat(provider, "Who owns the perceptron patent?")

        assert _answer(events).startswith(
            "What you entered was not a question whose answer can be confirmed in the course materials."
        )

    async def test_見分けには質問と検索した教材を渡す(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([], FakeEmbedder(), _NO_ANSWER)

        await post_chat(provider, "パーセプトロンの特許は誰が持っていますか")

        sent = {r["system"][0]["text"]: str(r["messages"]) for r in provider.check_requests}
        for instructions in (PARTS_ANSWER_INSTRUCTIONS, QUOTE_ANSWER_INSTRUCTIONS):
            assert "特許は誰が" in sent[instructions]
            assert "最も単純なニューラルネットワーク" in sent[instructions]
        assert "特許は誰が" in sent[MATERIAL_QUESTION_INSTRUCTIONS]
        assert "最も単純なニューラルネットワーク" not in sent[MATERIAL_QUESTION_INSTRUCTIONS]

    @pytest.mark.parametrize(
        "check",
        [
            {PARTS_ANSWER_INSTRUCTIONS: _parts(False, True)},
            {QUOTE_ANSWER_INSTRUCTIONS: '{"quote": "本文", "answerable": true}'},
            {PARTS_ANSWER_INSTRUCTIONS: "不明", QUOTE_ANSWER_INSTRUCTIONS: "不明"},
            {MATERIAL_QUESTION_INSTRUCTIONS: "NO"},
        ],
        ids=["一部に答えがある", "引用がある", "両方とも読み取れない", "教材への質問ではない"],
    )
    async def test_答えがないと言い切れなければモデルに答えさせる(
        self, post_chat: Any, check: _Checks
    ) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("答えです。")], FakeEmbedder(), _NO_ANSWER | check
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        assert _answer(events).startswith("答えです。")

    @pytest.mark.parametrize("unreadable", [PARTS_ANSWER_INSTRUCTIONS, QUOTE_ANSWER_INSTRUCTIONS])
    async def test_片方の応答だけを読み取れなければ読み取れたほうで決める(
        self, post_chat: Any, unreadable: str
    ) -> None:
        checks = _NO_ANSWER | {unreadable: '{"途中で切れた'}
        provider = _FakeBedrockProvider([], FakeEmbedder(), checks)

        events = await post_chat(provider, "パーセプトロンの特許は誰が持っていますか")

        assert _answer(events).startswith("入力された内容は、教材で答えが確認できる質問では")

    async def test_検索に失敗したときは見分けをせずモデルに伝えさせる(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("参照できません。")], _FailingEmbedder(), _NO_ANSWER
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        assert _answer(events) == "参照できません。"
        assert provider.check_requests == []

    async def test_2_回目の質問でも見分ける(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([], FakeEmbedder(), _NO_ANSWER)

        events = await post_chat(provider, "パーセプトロンの特許は？", "学習率の特許は？")

        assert _answer(events).startswith(
            "入力された内容は、教材で答えが確認できる質問ではありませんでした。"
        )
        sent = [r["system"][0]["text"] for r in provider.check_requests]
        assert sent.count(PARTS_ANSWER_INSTRUCTIONS) == 2

    async def test_両方の検索で見つかった教材は見分けに_1_度だけ渡す(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([], FakeEmbedder(), _NO_ANSWER)

        await post_chat(provider, "パーセプトロンの特許は誰が持っていますか")

        sent = {
            r["system"][0]["text"]: r["messages"][0]["content"][0]["text"]
            for r in provider.check_requests
        }
        materials = sent[PARTS_ANSWER_INSTRUCTIONS]
        assert materials.startswith("<materials>\n[quri:source:S1]")
        refs = re.findall(r"\[quri:source:S\d+\]", materials)
        assert refs
        assert len(refs) == len(set(refs))

    async def test_見分けに使ったトークンを回答の使用量に含める(self) -> None:
        async def answer(_messages: Any, _info: Any) -> AsyncIterator[str]:
            yield "答え"

        usage = RunUsage()
        model = AnswerabilityCheckedModel(
            FunctionModel(
                lambda _messages, _info: ModelResponse(parts=[TextPart("YES")]),
                stream_function=answer,
            )
        )
        messages: list[ModelMessage] = [
            ModelRequest(parts=[UserPromptPart("質問")]),
            ModelResponse(parts=[ToolCallPart("keyword_search", {}, "1")]),
            ModelRequest(parts=[ToolReturnPart("keyword_search", "本文", "1")]),
        ]
        run_context = RunContext(deps=None, model=model, usage=usage)

        async with model.request_stream(messages, None, ModelRequestParameters(), run_context):
            pass

        assert usage.input_tokens > 0
        assert usage.output_tokens >= 3


def _reminder(provider: _FakeBedrockProvider) -> str:
    """最後の要求で、検索結果の直後に書き添えた文"""
    content = provider.requests[-1]["messages"][-1]["content"]
    assert "toolResult" in content[0]
    return "".join(c["text"] for c in content if "text" in c)


def _named_parts(**answerable: bool) -> str:
    return json.dumps(
        {"parts": [{"asked": k, "quote": "", "answerable": v} for k, v in answerable.items()]}
    )


class TestPartlyMissing:
    """一部だけ教材に答えがある質問では、ない部分をモデルに書かせず、決まった文で伝える"""

    @pytest.mark.parametrize(
        ("reply", "expected"),
        [
            (_named_parts(利点=True, 料金=False, 歴史=False), (["利点"], ["料金", "歴史"])),
            (_named_parts(利点=True), None),
            (_named_parts(料金=False), None),
            ('{"parts": [{"asked": "利点", "answerable": true}, {"asked": "料金"}]}', None),
            ('{"parts": [{"asked": "利点", "answerable": true}, {"answerable": false}]}', None),
            ("読み取れない", None),
        ],
        ids=[
            "一部だけない",
            "全部ある",
            "全部ない",
            "有無が読めない",
            "聞かれたことが読めない",
            "全体",
        ],
    )
    def test_答えがある部分とない部分に分ける(
        self, reply: str, expected: tuple[list[str], list[str]] | None
    ) -> None:
        assert split_partly_missing(reply) == expected

    async def test_答えがある部分だけを答えさせ_ない部分は回答の最後に足す(
        self, post_chat: Any
    ) -> None:
        checks = {PARTS_ANSWER_INSTRUCTIONS: _named_parts(定義=True, 特許の数=False)}
        provider = _FakeBedrockProvider(
            [_text_turn("定義は", "こうです。")], FakeEmbedder(), checks
        )

        events = await post_chat(provider, "パーセプトロンの定義と特許の数は？")

        assert _answer(events) == (
            "定義はこうです。\n\n次の内容については、教材で答えを確認できませんでした。\n- 「特許の数」"
        )
        assert "<question>定義</question>" in _reminder(provider)
        assert "特許の数" not in _reminder(provider)

    async def test_日本語でない質問には英語の文を足す(self, post_chat: Any) -> None:
        checks = {PARTS_ANSWER_INSTRUCTIONS: _named_parts(definition=True, inventor=False)}
        provider = _FakeBedrockProvider([_text_turn("It is...")], FakeEmbedder(), checks)

        events = await post_chat(provider, "What is a perceptron, and who invented it?")

        assert _answer(events).endswith(
            '\n\nI could not confirm the following in the course materials.\n- "inventor"'
        )

    async def test_足した文も会話の続きでモデルに渡す(self, post_chat: Any) -> None:
        checks: _Checks = {
            PARTS_ANSWER_INSTRUCTIONS: [_named_parts(定義=True, 特許の数=False), _parts(True)]
        }
        provider = _FakeBedrockProvider(
            [_text_turn("答え"), _text_turn("次の答え")], FakeEmbedder(), checks
        )

        await post_chat(provider, "パーセプトロンの定義と特許の数は？", "学習率とは何ですか")

        assert "教材で答えを確認できませんでした" in str(provider.requests[-1]["messages"])

    async def test_教材への質問でなければ文を足さない(self, post_chat: Any) -> None:
        checks = {
            MATERIAL_QUESTION_INSTRUCTIONS: "NO",
            PARTS_ANSWER_INSTRUCTIONS: _named_parts(短く=True, 追加=False),
        }
        provider = _FakeBedrockProvider([_text_turn("答え")], FakeEmbedder(), checks)

        events = await post_chat(provider, "もっと短くして")

        assert _answer(events) == "答え"

    async def test_モデルが検索を重ねたときは文を足さない(self, post_chat: Any) -> None:
        """重ねた検索で、ない部分の答えが見つかることがある"""
        checks = {PARTS_ANSWER_INSTRUCTIONS: _named_parts(定義=True, 特許の数=False)}
        search = [
            {"messageStart": {"role": "assistant"}},
            {
                "contentBlockStart": {
                    "contentBlockIndex": 0,
                    "start": {"toolUse": {"toolUseId": "t1", "name": "vector_search"}},
                }
            },
            {
                "contentBlockDelta": {
                    "contentBlockIndex": 0,
                    "delta": {"toolUse": {"input": '{"query": "特許"}'}},
                }
            },
            {"contentBlockStop": {"contentBlockIndex": 0}},
            {"messageStop": {"stopReason": "tool_use"}},
            {"metadata": {"usage": {"inputTokens": 10, "outputTokens": 5, "totalTokens": 15}}},
        ]
        provider = _FakeBedrockProvider([search, _text_turn("答え")], FakeEmbedder(), checks)

        events = await post_chat(provider, "パーセプトロンの定義と特許の数は？")

        assert _answer(events) == "答え"


class TestAnswerReminder:
    """長い検索結果の後でも質問に答えられるよう、検索結果の直後に、今答える質問と答え方を書き添える"""

    async def test_教材への質問なら質問と答え方を書き添える(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("答え")], FakeEmbedder())

        await post_chat(provider, "パーセプトロンとは何ですか")

        reminder = _reminder(provider)
        assert "<question>パーセプトロンとは何ですか</question>" in reminder
        assert "using the search results above" in reminder
        assert "whole answer in Japanese" in reminder

    async def test_日本語でない質問には英語で答えるよう書き添える(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("Answer")], FakeEmbedder())

        await post_chat(provider, "What is a perceptron?")

        assert "whole answer in English" in _reminder(provider)

    async def test_教材への質問でなければ検索結果を使わず応えるよう書き添える(
        self, post_chat: Any
    ) -> None:
        checks = _NO_ANSWER | {MATERIAL_QUESTION_INSTRUCTIONS: "NO"}
        provider = _FakeBedrockProvider([_text_turn("どういたしまして")], FakeEmbedder(), checks)

        await post_chat(provider, "ありがとう")

        reminder = _reminder(provider)
        assert "<message>ありがとう</message>" in reminder
        assert "Ignore the search results above" in reminder

    async def test_教材への質問でなければ分けて尋ねた答えがあるとされても検索結果を使わせない(
        self, post_chat: Any
    ) -> None:
        checks = _NO_ANSWER | {
            MATERIAL_QUESTION_INSTRUCTIONS: "NO",
            PARTS_ANSWER_INSTRUCTIONS: _parts(True),
        }
        provider = _FakeBedrockProvider([_text_turn("どういたしまして")], FakeEmbedder(), checks)

        await post_chat(provider, "ありがとう")

        assert "Ignore the search results above" in _reminder(provider)

    @pytest.mark.parametrize("quote", ['{"quote": "本文", "answerable": true}', "読み取れない"])
    async def test_教材への質問でないと判定されても引用できないと言い切れなければ検索結果で答えさせる(
        self, post_chat: Any, quote: str
    ) -> None:
        checks = _NO_ANSWER | {
            MATERIAL_QUESTION_INSTRUCTIONS: "NO",
            QUOTE_ANSWER_INSTRUCTIONS: quote,
        }
        provider = _FakeBedrockProvider([_text_turn("答え")], FakeEmbedder(), checks)

        await post_chat(provider, "AI は会話を記憶しているのですか")

        assert "using the search results above" in _reminder(provider)

    async def test_検索に失敗したときは書き添えない(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("参照できません。")], _FailingEmbedder())

        await post_chat(provider, "パーセプトロンとは何ですか")

        assert _reminder(provider) == ""


class TestAnswerabilityFailure:
    """見分けに失敗したときは、確かめられていない内容をモデルに答えさせない"""

    @pytest.fixture(autouse=True)
    def no_wait(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(side_question, "RETRY_WAIT_SECONDS", (0, 0))

    @pytest.mark.parametrize(
        ("code", "status"),
        [
            ("ThrottlingException", 429),
            ("ServiceUnavailableException", 503),
            ("InternalServerException", 500),
        ],
    )
    async def test_一時的な失敗は_2_回までやり直し成功すれば見分けを続ける(
        self, post_chat: Any, code: str, status: int
    ) -> None:
        error = _bedrock_error(code, status)
        checks = _NO_ANSWER | {PARTS_ANSWER_INSTRUCTIONS: [error, error, _parts(False)]}
        provider = _FakeBedrockProvider([], FakeEmbedder(), checks)

        events = await post_chat(provider, "パーセプトロンの特許は誰が持っていますか")

        assert _answer(events).startswith("入力された内容は、教材で答えが確認できる質問では")
        assert len(provider.check_requests) == 5

    @pytest.mark.parametrize(
        ("question", "expected"),
        [
            (
                "パーセプトロンとは何ですか",
                "ただいま確認できません。少し待ってから、もう一度質問してください。",
            ),
            (
                "What is a perceptron?",
                "I cannot check the course materials right now. "
                "Please wait a moment and ask again.",
            ),
        ],
    )
    async def test_やり直しても失敗したら答えさせず待つよう案内する(
        self, post_chat: Any, question: str, expected: str
    ) -> None:
        checks: _Checks = {PARTS_ANSWER_INSTRUCTIONS: _bedrock_error("ThrottlingException", 429)}
        provider = _FakeBedrockProvider([], FakeEmbedder(), checks)

        events = await post_chat(provider, question)

        assert _answer(events) == expected
        assert provider.requests == []
        assert [e for e in events if "source" in e["type"]] == []
        sent = [r["system"][0]["text"] for r in provider.check_requests]
        assert sent.count(PARTS_ANSWER_INSTRUCTIONS) == 3

    async def test_待っても直らない失敗はやり直さずエラーとして伝える(self, post_chat: Any) -> None:
        checks: _Checks = {PARTS_ANSWER_INSTRUCTIONS: _bedrock_error("AccessDeniedException", 403)}
        provider = _FakeBedrockProvider([], FakeEmbedder(), checks)

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        assert _answer(events) == ""
        assert provider.requests == []
        assert events[-1] == {"type": "finish", "reason": "error"}
        sent = [r["system"][0]["text"] for r in provider.check_requests]
        assert sent.count(PARTS_ANSWER_INSTRUCTIONS) == 1


def _search_queries(events: list[dict]) -> dict[str, str]:
    return {
        e["toolName"]: e["input"]["query"] for e in events if e["type"] == "tool-input-available"
    }


class TestFollowUpQuestion:
    """前の会話に続く質問は、単独で通じる質問に書き直してから、検索と見分けをする"""

    _REWRITTEN = "パーセプトロンの学習率について、詳しく教えてください。"
    _REWRITE: _Checks = {
        NEEDS_CONVERSATION_INSTRUCTIONS: "YES",
        REWRITE_INSTRUCTIONS: _REWRITTEN,
    }

    @pytest.fixture(autouse=True)
    def no_wait(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(side_question, "RETRY_WAIT_SECONDS", (0, 0))

    @staticmethod
    def _sent(provider: _FakeBedrockProvider, instructions: str) -> list[str]:
        return [
            r["messages"][0]["content"][0]["text"]
            for r in provider.check_requests
            if r["system"][0]["text"] == instructions
        ]

    async def test_書き直した文で検索と見分けをし_モデルには元の質問と両方を渡す(
        self, post_chat: Any
    ) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("最初の答え"), _text_turn("次の答え")], FakeEmbedder(), self._REWRITE
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか", "それを詳しく")

        assert _search_queries(events) == {
            "keyword_search": extract_keywords(self._REWRITTEN),
            "vector_search": self._REWRITTEN,
        }
        assert self._REWRITTEN in self._sent(provider, PARTS_ANSWER_INSTRUCTIONS)[-1]
        texts = [
            c["text"]
            for m in provider.requests[-1]["messages"]
            if m["role"] == "user"
            for c in m["content"]
            if "text" in c
        ]
        assert "それを詳しく" in texts
        assert f"<question>{self._REWRITTEN}</question>" in _reminder(provider)
        assert _answer(events) == "次の答え"

    async def test_会話の最初の質問では書き直しを尋ねない(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("答え")], FakeEmbedder(), self._REWRITE)

        events = await post_chat(provider, "パーセプトロンとは何ですか")

        assert _search_queries(events)["vector_search"] == "パーセプトロンとは何ですか"
        assert self._sent(provider, REWRITE_INSTRUCTIONS) == []

    async def test_書き直しには直近の_3_往復と今回の質問を渡す(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn(f"答え{i}") for i in range(1, 6)], FakeEmbedder(), self._REWRITE
        )

        await post_chat(provider, *(f"質問{i}" for i in range(1, 6)))

        for instructions in (NEEDS_CONVERSATION_INSTRUCTIONS, REWRITE_INSTRUCTIONS):
            sent = self._sent(provider, instructions)[-1]
            assert re.findall(r"質問\d|答え\d", sent) == [
                *("質問2", "答え2", "質問3", "答え3", "質問4", "答え4"),
                "質問5",
            ]

    @pytest.mark.parametrize(
        "checks",
        [
            {NEEDS_CONVERSATION_INSTRUCTIONS: "NO"},
            {REWRITE_INSTRUCTIONS: "学習率とは何ですか？"},
            {REWRITE_INSTRUCTIONS: "<message>\n\n</message>"},
        ],
        ids=["書き直しが要らない", "記号だけの違い", "書き直しが空"],
    )
    async def test_書き直しを使わないときは元の質問で検索する(
        self, post_chat: Any, checks: _Checks
    ) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("最初の答え"), _text_turn("次の答え")],
            FakeEmbedder(),
            self._REWRITE | checks,
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか", "学習率とは何ですか")

        assert _search_queries(events)["vector_search"] == "学習率とは何ですか"

    async def test_日本語でない質問は日本語に書き直さないよう指示し案内も英語で返す(
        self, post_chat: Any
    ) -> None:
        checks = _NO_ANSWER | self._REWRITE
        provider = _FakeBedrockProvider([], FakeEmbedder(), checks)

        events = await post_chat(provider, "パーセプトロンとは何ですか", "Why is that?")

        assert "Do not write in Japanese." in self._sent(provider, REWRITE_INSTRUCTIONS)[-1]
        assert _answer(events).startswith("What you entered was not a question")

    async def test_書き直しの一時的な失敗は_2_回までやり直す(self, post_chat: Any) -> None:
        error = _bedrock_error("ThrottlingException", 429)
        provider = _FakeBedrockProvider(
            [_text_turn("最初の答え"), _text_turn("次の答え")],
            FakeEmbedder(),
            self._REWRITE | {REWRITE_INSTRUCTIONS: [error, error, self._REWRITTEN]},
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか", "それを詳しく")

        assert _search_queries(events)["vector_search"] == self._REWRITTEN

    async def test_書き直しに失敗したら検索も回答もせず待つよう案内する(
        self, post_chat: Any
    ) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("最初の答え")],
            FakeEmbedder(),
            self._REWRITE | {REWRITE_INSTRUCTIONS: _bedrock_error("ThrottlingException", 429)},
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか", "それを詳しく")

        assert _answer(events) == (
            "ただいま確認できません。少し待ってから、もう一度質問してください。"
        )
        assert _search_queries(events) == {}
        assert len(provider.requests) == 1

    async def test_待っても直らない失敗はエラーとして伝える(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider(
            [_text_turn("最初の答え")],
            FakeEmbedder(),
            self._REWRITE | {REWRITE_INSTRUCTIONS: _bedrock_error("AccessDeniedException", 403)},
        )

        events = await post_chat(provider, "パーセプトロンとは何ですか", "それを詳しく")

        assert _answer(events) == ""
        assert events[-1] == {"type": "finish", "reason": "error"}
