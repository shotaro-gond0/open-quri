"""AgentSettings - アプリケーション設定"""

import sys
from typing import Literal

from pydantic_settings import BaseSettings

# 検索ツール 1 回あたりに AI へ返す件数（top_k）の既定値
DEFAULT_TOP_K = 5

# 検索ツール 1 回あたりに返す件数（top_k）。
# 次の変数が定義されていればその値を、コメントアウトされていれば既定値（DEFAULT_TOP_K = 5）を使う。
# キーワード検索は上位 N ブロック、ベクトル検索は上位 N チャンク（同じブロックの重複を含む）を返す。
KEYWORD_SEARCH_TOP_K = 5
VECTOR_SEARCH_TOP_K = 15

# チャット応答と質問の埋め込みに使う API の提供元。索引を作るときにも同じ値を使う
LlmProviderName = Literal["openai", "gemini", "bedrock"]

# LLM_PROVIDER=bedrock のときの埋め込みモデル（Titan Text Embeddings V2 / Nova Multimodal Embeddings）
BedrockEmbeddingName = Literal["titan", "nova"]


def configured_top_k(name: str) -> int:
    """このモジュールに変数 `name` が定義されていればその値を、なければ既定値を返す。

    Raises:
        ValueError: 値が 1 以上の整数でない場合（設定の誤りを起動時に知らせる）
    """
    value = getattr(sys.modules[__name__], name, DEFAULT_TOP_K)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} は 1 以上の整数にしてください（現在の値: {value!r}）")
    return value


class AgentSettings(BaseSettings):
    """アプリケーション設定"""

    llm_provider: LlmProviderName = "openai"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    # Bedrock は API キーではなく AWS の認証情報を使う。プロファイルが空なら AWS の既定の順で探す
    aws_profile: str = ""
    aws_region: str = "us-east-1"
    bedrock_embedding: BedrockEmbeddingName = "titan"
    answer_agent_model_name: str = ""
    index_db_path: str = "data/index.sqlite"
    chat_db_path: str = "data/chat.sqlite"
    materials_dir: str = "data/materials"
    public_base_url: str = "http://localhost:8001"
    cors_origins: str = "http://localhost:5173"
    # 1 にすると、質問ごとに回答までの流れをターミナルと quri_trace_file（JSONL）に書き出す
    quri_trace: bool = False
    quri_trace_file: str = "data/traces.jsonl"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def require_api_key(self) -> str:
        """LLM_PROVIDER に対応する API キーを返す。

        Raises:
            RuntimeError: そのキーが未設定の場合（設定方法を案内する）
            ValueError: API キーを使わない提供元（bedrock）の場合
        """
        match self.llm_provider:
            case "openai":
                api_key, env_name, placeholder = self.openai_api_key, "OPENAI_API_KEY", "openai"
            case "gemini":
                api_key, env_name, placeholder = self.gemini_api_key, "GEMINI_API_KEY", "gemini"
            case "bedrock":
                raise ValueError("LLM_PROVIDER=bedrock は API キーを使いません")
        if not api_key:
            raise RuntimeError(
                f"{env_name} が設定されていません（LLM_PROVIDER={self.llm_provider}）。\n"
                ".env ファイルに以下を設定してください:\n"
                f"  {env_name}=<your-{placeholder}-api-key>"
            )
        return api_key
