"""Amazon Bedrock による Embedder 実装

boto3 は同期の SDK で、どちらのモデルも 1 回の呼び出しで 1 テキストしか埋め込めない。
そのため、スレッドで呼び出し、複数のテキストは同時に呼ぶ数を抑えて並行に埋め込む。
"""

import asyncio
import json
from typing import Any, Literal, Protocol

from src.infrastructure.index_db import EmbeddingModel

# 2 つのモデルの検索の結果を同じ条件で比べるため、次元数をそろえる
TITAN_EMBEDDING_MODEL = EmbeddingModel(name="amazon.titan-embed-text-v2:0", dimensions=1024)
NOVA_EMBEDDING_MODEL = EmbeddingModel(
    name="amazon.nova-2-multimodal-embeddings-v1:0", dimensions=1024
)

# 索引づくりで、回数の制限に達しにくくするための同時呼び出し数
_MAX_CONCURRENCY = 4


class BedrockRuntimeClient(Protocol):
    """boto3 の bedrock-runtime クライアントのうち、埋め込みに使う操作"""

    def invoke_model(self, *, modelId: str, body: str) -> dict[str, Any]:  # noqa: N803
        """モデルを 1 回呼び出す"""
        ...


async def _invoke(
    client: BedrockRuntimeClient, model: EmbeddingModel, body: dict[str, Any]
) -> dict[str, Any]:
    def call() -> dict[str, Any]:
        response = client.invoke_model(modelId=model.name, body=json.dumps(body))
        return json.loads(response["body"].read())

    return await asyncio.to_thread(call)


class TitanEmbedder:
    """Titan Text Embeddings V2 による Embedder 実装"""

    model = TITAN_EMBEDDING_MODEL

    def __init__(self, client: BedrockRuntimeClient):
        self._client = client

    async def embed(self, text: str) -> list[float]:
        result = await _invoke(
            self._client,
            self.model,
            {"inputText": text, "dimensions": self.model.dimensions, "normalize": True},
        )
        return result["embedding"]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        limit = asyncio.Semaphore(_MAX_CONCURRENCY)

        async def embed_one(text: str) -> list[float]:
            async with limit:
                return await self.embed(text)

        return list(await asyncio.gather(*(embed_one(t) for t in texts)))


class NovaEmbedder:
    """Nova Multimodal Embeddings による Embedder 実装

    用途（embeddingPurpose）で表現が変わるため、質問はテキストの検索用、
    教材のチャンクは索引用として埋め込む。
    """

    model = NOVA_EMBEDDING_MODEL

    def __init__(self, client: BedrockRuntimeClient):
        self._client = client

    async def embed(self, text: str) -> list[float]:
        return await self._embed(text, purpose="TEXT_RETRIEVAL")

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        limit = asyncio.Semaphore(_MAX_CONCURRENCY)

        async def embed_one(text: str) -> list[float]:
            async with limit:
                return await self._embed(text, purpose="GENERIC_INDEX")

        return list(await asyncio.gather(*(embed_one(t) for t in texts)))

    async def _embed(
        self, text: str, *, purpose: Literal["TEXT_RETRIEVAL", "GENERIC_INDEX"]
    ) -> list[float]:
        result = await _invoke(
            self._client,
            self.model,
            {
                "taskType": "SINGLE_EMBEDDING",
                "singleEmbeddingParams": {
                    "embeddingPurpose": purpose,
                    "embeddingDimension": self.model.dimensions,
                    "text": {"truncationMode": "END", "value": text},
                },
            },
        )
        return result["embeddings"][0]["embedding"]
