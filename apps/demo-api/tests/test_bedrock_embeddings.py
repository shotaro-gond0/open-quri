"""Bedrock の埋め込み（TitanEmbedder / NovaEmbedder）のテスト

boto3 のクライアントの代わりを渡し、Bedrock に送る内容と、返ってきた埋め込みの扱いを確かめる。
"""

import io
import json
import threading
from typing import Any

from src.infrastructure.bedrock_embeddings import (
    NOVA_EMBEDDING_MODEL,
    TITAN_EMBEDDING_MODEL,
    NovaEmbedder,
    TitanEmbedder,
)


class RecordingBedrockClient:
    """invoke_model に送られた内容を記録し、本文の文字数を先頭に入れた埋め込みを返す"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._lock = threading.Lock()

    def invoke_model(self, *, modelId: str, body: str) -> dict[str, Any]:  # noqa: N803
        sent = json.loads(body)
        with self._lock:
            self.calls.append((modelId, sent))
        if "inputText" in sent:
            payload: dict[str, Any] = {"embedding": [float(len(sent["inputText"])), 0.5]}
        else:
            text = sent["singleEmbeddingParams"]["text"]["value"]
            payload = {
                "embeddings": [{"embeddingType": "TEXT", "embedding": [float(len(text)), 0.5]}]
            }
        return {"body": io.BytesIO(json.dumps(payload).encode())}


class TestTitanEmbedder:
    async def test_次元数と正規化を指定して埋め込む(self) -> None:
        client = RecordingBedrockClient()

        vector = await TitanEmbedder(client).embed("質問")

        assert vector == [2.0, 0.5]
        assert client.calls == [
            (
                TITAN_EMBEDDING_MODEL.name,
                {
                    "inputText": "質問",
                    "dimensions": TITAN_EMBEDDING_MODEL.dimensions,
                    "normalize": True,
                },
            )
        ]

    async def test_複数のチャンクの埋め込みを入力順に返す(self) -> None:
        vectors = await TitanEmbedder(RecordingBedrockClient()).embed_batch(
            ["あ", "いい", "ううう"]
        )

        assert vectors == [[1.0, 0.5], [2.0, 0.5], [3.0, 0.5]]


class TestNovaEmbedder:
    async def test_質問はテキスト検索用として埋め込む(self) -> None:
        client = RecordingBedrockClient()

        vector = await NovaEmbedder(client).embed("質問")

        assert vector == [2.0, 0.5]
        ((model_id, sent),) = client.calls
        assert model_id == NOVA_EMBEDDING_MODEL.name
        params = sent["singleEmbeddingParams"]
        assert params["embeddingPurpose"] == "TEXT_RETRIEVAL"
        assert params["embeddingDimension"] == NOVA_EMBEDDING_MODEL.dimensions

    async def test_教材のチャンクは索引用として入力順に埋め込む(self) -> None:
        client = RecordingBedrockClient()

        vectors = await NovaEmbedder(client).embed_batch(["あ", "いい"])

        assert vectors == [[1.0, 0.5], [2.0, 0.5]]
        purposes = {sent["singleEmbeddingParams"]["embeddingPurpose"] for _, sent in client.calls}
        assert purposes == {"GENERIC_INDEX"}
