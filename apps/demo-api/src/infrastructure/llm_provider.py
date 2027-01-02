"""LLM_PROVIDER ごとの、チャット応答のモデルと質問の埋め込みの組み立て

チャット応答と埋め込みは同じ提供元の API キー（Bedrock は AWS の認証情報）1 つで動かす。Gemini は、講座の演習で
受講生が Google AI Studio の無料枠のキーだけで demo-api を動かせるようにするためのもの。
"""

from typing import Any, Protocol, cast

import boto3
from botocore.exceptions import BotoCoreError
from google import genai
from pydantic_ai.models import Model
from pydantic_ai.models.bedrock import BedrockConverseModel
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.bedrock import BedrockProvider
from pydantic_ai.providers.google import GoogleProvider
from quri_chat_core.domain.model_policy import ModelPolicy
from quri_chat_core.infrastructure.agent_factory import create_openai_model
from quri_chat_core.infrastructure.config import OpenAICredentials, build_async_openai_client

from src.config import AgentSettings, BedrockEmbeddingName
from src.infrastructure.answerability import AnswerabilityCheckedModel
from src.infrastructure.bedrock_chat import SearchFirstModel, ThinkingFilteredClient
from src.infrastructure.bedrock_embeddings import NovaEmbedder, TitanEmbedder
from src.infrastructure.embeddings import Embedder, GeminiEmbedder, OpenAIEmbedder


class LlmProvider(Protocol):
    """チャット応答のモデルと質問の埋め込みを、同じ提供元から作る"""

    def create_chat_model(self, model_name: str) -> Model:
        """ANSWER_AGENT_MODEL_NAME のモデルを作る"""
        ...

    def create_embedder(self) -> Embedder:
        """検索と索引づくりに使う埋め込みを作る"""
        ...


class OpenAILlmProvider:
    """OpenAI API で応答と埋め込みを作る"""

    def __init__(self, api_key: str):
        self._creds = OpenAICredentials(api_key=api_key)

    def create_chat_model(self, model_name: str) -> Model:
        return create_openai_model(ModelPolicy(answer_agent_model_name=model_name), self._creds)

    def create_embedder(self) -> Embedder:
        return OpenAIEmbedder(client=build_async_openai_client(self._creds))


class GeminiLlmProvider:
    """Gemini API（Google AI Studio のキー）で応答と埋め込みを作る"""

    def __init__(self, client: genai.Client):
        self._client = client

    def create_chat_model(self, model_name: str) -> Model:
        return GoogleModel(model_name, provider=GoogleProvider(client=self._client))

    def create_embedder(self) -> Embedder:
        return GeminiEmbedder(self._client)


class BedrockLlmProvider:
    """Amazon Bedrock（AWS の認証情報）で応答と埋め込みを作る"""

    def __init__(self, session: boto3.Session, embedding: BedrockEmbeddingName):
        self._client = session.client("bedrock-runtime")
        self._embedding = embedding

    def create_chat_model(self, model_name: str) -> Model:
        client = cast(Any, ThinkingFilteredClient(self._client))
        model = BedrockConverseModel(model_name, provider=BedrockProvider(bedrock_client=client))
        return SearchFirstModel(AnswerabilityCheckedModel(model))

    def create_embedder(self) -> Embedder:
        match self._embedding:
            case "titan":
                return TitanEmbedder(self._client)
            case "nova":
                return NovaEmbedder(self._client)


def _create_aws_session(settings: AgentSettings) -> boto3.Session:
    """AWS の認証情報を読み込む。期限切れは質問のたびの失敗になるので、起動時に確かめる。

    Raises:
        RuntimeError: 認証情報がないか、期限が切れている場合（設定方法を案内する）
    """
    try:
        session = boto3.Session(
            profile_name=settings.aws_profile or None, region_name=settings.aws_region
        )
        credentials = session.get_credentials()
        if credentials is not None:
            credentials.get_frozen_credentials()
            return session
        cause: BotoCoreError | None = None
    except BotoCoreError as e:
        cause = e
    raise RuntimeError(
        "AWS の認証情報を読み込めません（LLM_PROVIDER=bedrock）。\n"
        "ログインの期限が切れている場合は、次のコマンドでログインし直してください:\n"
        "  aws sso login --profile <your-aws-profile>\n"
        ".env ファイルに以下を設定してください:\n"
        "  AWS_PROFILE=<your-aws-profile>"
    ) from cause


def create_llm_provider(settings: AgentSettings) -> LlmProvider:
    """LLM_PROVIDER に応じた LlmProvider を作る。

    Raises:
        RuntimeError: LLM_PROVIDER に対応する API キーか AWS の認証情報がない場合
    """
    match settings.llm_provider:
        case "openai":
            return OpenAILlmProvider(settings.require_api_key())
        case "gemini":
            return GeminiLlmProvider(genai.Client(api_key=settings.require_api_key()))
        case "bedrock":
            return BedrockLlmProvider(_create_aws_session(settings), settings.bedrock_embedding)
