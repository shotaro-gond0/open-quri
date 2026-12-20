"""ユーザー設定 API のテスト"""

import sqlite3

import pytest
from httpx import AsyncClient
from pydantic_ai.models.test import TestModel

from src import config, main
from src.config import AgentSettings
from src.infrastructure.embeddings import Embedder
from tests.conftest import FakeEmbedder


class TestGetUserSettings:
    """GET /v1/users/me/settings"""

    async def test_デフォルトのdisplay_localeはjaである(self, client: AsyncClient) -> None:
        response = await client.get("/v1/users/me/settings")
        assert response.status_code == 200
        data = response.json()
        assert data["display_locale"] == "ja"


class TestPatchUserSettings:
    """PATCH /v1/users/me/settings"""

    async def test_display_localeを変更できる(self, client: AsyncClient) -> None:
        response = await client.patch("/v1/users/me/settings", json={"display_locale": "en"})
        assert response.status_code == 204

    async def test_変更後にGETするとenになる(self, client: AsyncClient) -> None:
        await client.patch("/v1/users/me/settings", json={"display_locale": "en"})
        response = await client.get("/v1/users/me/settings")
        assert response.status_code == 200
        assert response.json()["display_locale"] == "en"

    async def test_jaに戻せる(self, client: AsyncClient) -> None:
        await client.patch("/v1/users/me/settings", json={"display_locale": "en"})
        await client.patch("/v1/users/me/settings", json={"display_locale": "ja"})
        response = await client.get("/v1/users/me/settings")
        assert response.json()["display_locale"] == "ja"

    async def test_demo_apiが対応していない言語コードは422になる(self, client: AsyncClient) -> None:
        # demo-api は ja/en のみ対応（available-locales が返す集合の外）
        response = await client.patch("/v1/users/me/settings", json={"display_locale": "fr"})
        assert response.status_code == 422

    async def test_未対応の言語コードでは設定が変更されない(self, client: AsyncClient) -> None:
        await client.patch("/v1/users/me/settings", json={"display_locale": "fr"})
        response = await client.get("/v1/users/me/settings")
        assert response.json()["display_locale"] == "ja"

    async def test_パターンに違反する言語コードは422になる(self, client: AsyncClient) -> None:
        response = await client.patch("/v1/users/me/settings", json={"display_locale": "EN"})
        assert response.status_code == 422


class TestListMyAvailableLocales:
    """GET /v1/users/me/available-locales"""

    async def test_対応言語一覧が昇順で返る(self, client: AsyncClient) -> None:
        response = await client.get("/v1/users/me/available-locales")
        assert response.status_code == 200
        assert response.json() == {"locales": ["en", "ja"]}


class TestPutUsersMe:
    """PUT /v1/users/me"""

    async def test_200とexternal_idが返る(self, client: AsyncClient) -> None:
        response = await client.put("/v1/users/me")
        assert response.status_code == 200
        assert response.json() == {"external_id": "00000000-0000-0000-0000-000000000001"}

    async def test_冪等である(self, client: AsyncClient) -> None:
        r1 = await client.put("/v1/users/me")
        r2 = await client.put("/v1/users/me")
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json() == r2.json()


class TestConfiguredTopK:
    """config.py の KEYWORD_SEARCH_TOP_K / VECTOR_SEARCH_TOP_K の読み取り"""

    def test_変数が定義されていればその値を使う(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(config, "KEYWORD_SEARCH_TOP_K", 12, raising=False)

        assert config.configured_top_k("KEYWORD_SEARCH_TOP_K") == 12

    def test_変数が定義されていなければ既定値5を使う(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # config.py でコメントアウトされた状態を再現する
        monkeypatch.delattr(config, "VECTOR_SEARCH_TOP_K", raising=False)

        assert config.configured_top_k("VECTOR_SEARCH_TOP_K") == 5

    def test_キーワード検索とベクトル検索で別々の値を指定できる(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(config, "KEYWORD_SEARCH_TOP_K", 3, raising=False)
        monkeypatch.setattr(config, "VECTOR_SEARCH_TOP_K", 15, raising=False)

        assert config.configured_top_k("KEYWORD_SEARCH_TOP_K") == 3
        assert config.configured_top_k("VECTOR_SEARCH_TOP_K") == 15

    @pytest.mark.parametrize("bad", [0, -1, "5", 2.5, True, None])
    def test_1以上の整数でない値はエラーになる(
        self, monkeypatch: pytest.MonkeyPatch, bad: object
    ) -> None:
        monkeypatch.setattr(config, "KEYWORD_SEARCH_TOP_K", bad, raising=False)

        with pytest.raises(ValueError, match="KEYWORD_SEARCH_TOP_K"):
            config.configured_top_k("KEYWORD_SEARCH_TOP_K")

    @pytest.mark.parametrize(
        ("keyword_top_k", "vector_top_k"),
        [(3, 15), (None, None)],
        ids=["変数が定義されている", "変数がコメントアウトされている"],
    )
    def test_create_app_は検索クラスに設定の値か既定値を渡す(
        self,
        monkeypatch: pytest.MonkeyPatch,
        agent_settings: AgentSettings,
        index_conn: sqlite3.Connection,
        keyword_top_k: int | None,
        vector_top_k: int | None,
    ) -> None:
        for name, value in (
            ("KEYWORD_SEARCH_TOP_K", keyword_top_k),
            ("VECTOR_SEARCH_TOP_K", vector_top_k),
        ):
            if value is None:
                monkeypatch.delattr(config, name, raising=False)
            else:
                monkeypatch.setattr(config, name, value, raising=False)
        seen: dict[str, int] = {}

        class SpyKeyword(main.SqliteKeywordRetriever):
            def __init__(self, conn: sqlite3.Connection, *, top_k: int = 5):
                seen["keyword"] = top_k
                super().__init__(conn, top_k=top_k)

        class SpyVector(main.SqliteVectorRetriever):
            def __init__(self, conn: sqlite3.Connection, embedder: Embedder, *, top_k: int = 5):
                seen["vector"] = top_k
                super().__init__(conn, embedder, top_k=top_k)

        class FakeProvider:
            def create_chat_model(self, _model_name: str) -> TestModel:
                return TestModel()

            def create_embedder(self) -> FakeEmbedder:
                return FakeEmbedder()

        monkeypatch.setattr(main, "SqliteKeywordRetriever", SpyKeyword)
        monkeypatch.setattr(main, "SqliteVectorRetriever", SpyVector)

        main.create_app(agent_settings, index_conn=index_conn, llm_provider=FakeProvider())

        assert seen == {"keyword": keyword_top_k or 5, "vector": vector_top_k or 5}
