"""索引の本文を変えずに、埋め込みだけを作り直す処理のテスト"""

import sqlite3
import struct
from pathlib import Path

import pytest

from src.infrastructure.index_db import EmbeddingModel, create_index_schema, get_index_meta
from src.infrastructure.index_reembedder import reembed_index

_OLD_MODEL = EmbeddingModel(name="old-model", dimensions=3)
_NEW_MODEL = EmbeddingModel(name="new-model", dimensions=2)


class LengthEmbedder:
    """本文の文字数を先頭に入れた埋め込みを返す"""

    model = _NEW_MODEL

    async def embed(self, text: str) -> list[float]:
        return [float(len(text)), 0.5]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed(t) for t in texts]


class FailingEmbedder(LengthEmbedder):
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError(f"埋め込みに失敗（{len(texts)} 件）")


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "source.sqlite"
    conn = sqlite3.connect(path)
    create_index_schema(conn, embedding_model=_OLD_MODEL)
    conn.execute("INSERT INTO courses (slug, title) VALUES ('c', 'コース')")
    conn.execute("INSERT INTO lectures (course_slug, slug, title) VALUES ('c', 'l', '講義')")
    conn.execute(
        "INSERT INTO materials (id, course_slug, lecture_slug, title, file_name) "
        "VALUES ('m', 'c', 'l', '資料', 'a.pdf')"
    )
    conn.execute(
        "INSERT INTO blocks (id, material_id, block_number, content, page_number) "
        "VALUES ('b', 'm', 1, '本文', 7)"
    )
    for idx, text in enumerate(["あ", "いい", "ううう"]):
        conn.execute(
            "INSERT INTO chunks (block_id, chunk_idx, chunk_text, embedding) VALUES ('b', ?, ?, ?)",
            (idx, text, struct.pack("<3f", 0.0, 0.0, 0.0)),
        )
    conn.commit()
    conn.close()
    return path


class TestReembedIndex:
    async def test_本文とページを保ち_埋め込みとモデルの記録だけを替える(
        self, source: Path, tmp_path: Path
    ) -> None:
        output = tmp_path / "output.sqlite"

        count = await reembed_index(source, output, LengthEmbedder())

        assert count == 3
        conn = sqlite3.connect(output)
        conn.row_factory = sqlite3.Row
        chunks = conn.execute("SELECT chunk_text, embedding FROM chunks ORDER BY chunk_idx")
        assert [(r["chunk_text"], struct.unpack("<2f", r["embedding"])) for r in chunks] == [
            ("あ", (1.0, 0.5)),
            ("いい", (2.0, 0.5)),
            ("ううう", (3.0, 0.5)),
        ]
        assert conn.execute("SELECT page_number FROM blocks").fetchone()[0] == 7
        assert get_index_meta(conn, "embedding_model") == _NEW_MODEL.name
        assert get_index_meta(conn, "embedding_dimensions") == str(_NEW_MODEL.dimensions)

    async def test_元の索引は変えない(self, source: Path, tmp_path: Path) -> None:
        before = source.read_bytes()

        await reembed_index(source, tmp_path / "output.sqlite", LengthEmbedder())

        assert source.read_bytes() == before

    async def test_出力先がすでにあれば上書きしない(self, source: Path, tmp_path: Path) -> None:
        output = tmp_path / "output.sqlite"
        output.write_text("既存")

        with pytest.raises(FileExistsError):
            await reembed_index(source, output, LengthEmbedder())

        assert output.read_text() == "既存"

    async def test_途中で失敗したら_途中までの索引を残さない(
        self, source: Path, tmp_path: Path
    ) -> None:
        output = tmp_path / "output.sqlite"

        with pytest.raises(RuntimeError, match="埋め込みに失敗"):
            await reembed_index(source, output, FailingEmbedder())

        assert [p.name for p in tmp_path.iterdir()] == ["source.sqlite"]
