"""LLM_PROVIDER=bedrock でのチャットのテスト

create_app が組み立てる本物のチャットエンジンを使い、Bedrock の呼び出しだけを差し替える。
モデルの判断によらず教材を検索してから答えることと、思考の文を画面に出さないことを確かめる。
"""

import sqlite3
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import boto3
import pytest
from httpx import ASGITransport, AsyncClient

from src.config import AgentSettings
from src.infrastructure.bedrock_chat import ThinkingTextFilter, extract_keywords
from src.infrastructure.embeddings import Embedder
from src.infrastructure.llm_provider import BedrockLlmProvider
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


def _text_turn(*texts: str) -> list[dict[str, Any]]:
    return [
        {"messageStart": {"role": "assistant"}},
        *({"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": t}}} for t in texts),
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"messageStop": {"stopReason": "end_turn"}},
        {"metadata": {"usage": {"inputTokens": 10, "outputTokens": 5, "totalTokens": 15}}},
    ]


def _basis_turn(ref: str) -> list[dict[str, Any]]:
    args = f'{{"answer_type": "grounded", "used_source_refs": ["{ref}"]}}'
    tool = {"toolUseId": "basis-1", "name": "record_answer_basis"}
    return [
        {"messageStart": {"role": "assistant"}},
        {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "<thinking>根拠"}}},
        {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "を記録</thinking>\n"}}},
        {"contentBlockStop": {"contentBlockIndex": 0}},
        {"contentBlockStart": {"contentBlockIndex": 1, "start": {"toolUse": tool}}},
        {"contentBlockDelta": {"contentBlockIndex": 1, "delta": {"toolUse": {"input": args}}}},
        {"contentBlockStop": {"contentBlockIndex": 1}},
        {"messageStop": {"stopReason": "tool_use"}},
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


class _FakeBedrockProvider(BedrockLlmProvider):
    """converse_stream と埋め込みだけを差し替えた BedrockLlmProvider"""

    def __init__(self, turns: list[list[dict[str, Any]]], embedder: Embedder):
        session = boto3.Session(
            aws_access_key_id="fake", aws_secret_access_key="fake", region_name="us-east-1"
        )
        super().__init__(session, "titan")
        self.requests: list[dict[str, Any]] = []
        self._turns = turns
        self._embedder = embedder
        self._client.converse_stream = self._converse_stream

    def _converse_stream(self, **params: Any) -> dict[str, Any]:
        self.requests.append(params)
        return {
            "stream": _FakeEventStream(self._turns.pop(0)),
            "ResponseMetadata": {"RequestId": "fake-request"},
        }

    def create_embedder(self) -> Embedder:
        return self._embedder


@pytest.fixture
async def post_chat(index_conn: sqlite3.Connection, tmp_path: Path) -> AsyncIterator[Any]:
    async def post(provider: _FakeBedrockProvider, *messages: str) -> list[dict]:
        settings = AgentSettings(
            llm_provider="bedrock",
            answer_agent_model_name="amazon.nova-lite-v1:0",
            chat_db_path=str(tmp_path / "chat.sqlite"),
            materials_dir=str(tmp_path / "materials"),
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
        return events

    yield post


def _answer(events: list[dict]) -> str:
    return "".join(e["delta"] for e in events if e["type"] == "text-delta")


class TestBedrockChat:
    async def test_モデルが検索を選ばなくても両方の検索の結果を渡してから答えさせる(
        self, post_chat: Any
    ) -> None:
        provider = _FakeBedrockProvider(
            [
                _basis_turn("S1"),
                _text_turn("<thinking>", "考え", "</thinking>", "\n答え", "です。"),
            ],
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
        # 思考の文は出さず、検索した教材を出典に示す
        assert _answer(events) == "答えです。"
        assert "thinking" not in str(events)
        assert "NN 講義ノート" in str([e for e in events if "source" in e["type"]])

    async def test_語を取り出せない質問では意味の検索だけをする(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("答えです。")], FakeEmbedder())

        await post_chat(provider, "それはなぜ？")

        first = provider.requests[0]["messages"]
        names = [c["toolUse"]["name"] for m in first for c in m["content"] if "toolUse" in c]
        assert names == ["vector_search"]

    async def test_検索に失敗したらエラーをモデルに伝える(self, post_chat: Any) -> None:
        provider = _FakeBedrockProvider([_text_turn("参照できません。")], _FailingEmbedder())

        await post_chat(provider, "それはなぜ？")

        assert "教材検索でエラーが発生しました" in str(provider.requests[0]["messages"])
