"""LLM_PROVIDER ごとのチャットモデルと埋め込みの組み立てのテスト"""

import boto3
import pytest
from pydantic_ai.models.bedrock import BedrockConverseModel
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.openai import OpenAIResponsesModel

from src.config import AgentSettings
from src.infrastructure.answerability import AnswerabilityCheckedModel
from src.infrastructure.bedrock_chat import SearchFirstModel
from src.infrastructure.bedrock_embeddings import NovaEmbedder, TitanEmbedder
from src.infrastructure.embeddings import GeminiEmbedder, OpenAIEmbedder
from src.infrastructure.llm_provider import BedrockLlmProvider, create_llm_provider


class TestCreateLlmProvider:
    def test_OpenAIではOpenAIのチャットモデルと埋め込みを使う(self) -> None:
        provider = create_llm_provider(
            AgentSettings(llm_provider="openai", openai_api_key="sk-fake")
        )

        model = provider.create_chat_model("gpt-5.4")

        assert isinstance(model, OpenAIResponsesModel)
        assert model.model_name == "gpt-5.4"
        assert isinstance(provider.create_embedder(), OpenAIEmbedder)

    def test_GeminiではGeminiのチャットモデルと埋め込みを使う(self) -> None:
        provider = create_llm_provider(
            AgentSettings(llm_provider="gemini", gemini_api_key="gemini-fake")
        )

        model = provider.create_chat_model("gemini-3.5-flash-lite")

        assert isinstance(model, GoogleModel)
        assert model.model_name == "gemini-3.5-flash-lite"
        assert isinstance(provider.create_embedder(), GeminiEmbedder)


def _fake_session() -> boto3.Session:
    return boto3.Session(
        aws_access_key_id="fake", aws_secret_access_key="fake", region_name="us-east-1"
    )


class TestBedrockLlmProvider:
    def test_Converse_APIのチャットモデルを使う(self) -> None:
        provider = BedrockLlmProvider(_fake_session(), "titan")

        model = provider.create_chat_model("amazon.nova-lite-v1:0")

        # 必ず教材を検索し、答えの有無を見分けてから答えさせるため、Bedrock のモデルを包んでいる
        assert isinstance(model, SearchFirstModel)
        assert isinstance(model.wrapped, AnswerabilityCheckedModel)
        assert isinstance(model.wrapped.wrapped, BedrockConverseModel)
        assert model.model_name == "amazon.nova-lite-v1:0"

    def test_設定に応じて埋め込みモデルを選ぶ(self) -> None:
        titan = BedrockLlmProvider(_fake_session(), "titan").create_embedder()
        nova = BedrockLlmProvider(_fake_session(), "nova").create_embedder()

        assert isinstance(titan, TitanEmbedder)
        assert isinstance(nova, NovaEmbedder)

    def test_AWSのプロファイルがなければ設定方法を案内する(self) -> None:
        settings = AgentSettings(llm_provider="bedrock", aws_profile="no-such-profile-for-test")

        with pytest.raises(RuntimeError, match="aws sso login"):
            create_llm_provider(settings)
