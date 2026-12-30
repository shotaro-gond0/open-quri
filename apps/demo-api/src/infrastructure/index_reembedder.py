"""教材ファイルなしで、索引の埋め込みだけを別のモデルで作り直す

配布された索引には、画像の説明など、教材ファイルから作り直せない本文が入っている。
そのため、索引に入っているチャンクの本文をそのまま使って埋め込む。
"""

import shutil
import sqlite3
from pathlib import Path

from src.infrastructure.embeddings import Embedder
from src.infrastructure.index_db import create_index_schema
from src.infrastructure.retrieval.sqlite_retriever import _embedding_to_blob

_BATCH_SIZE = 100


async def reembed_index(source: Path, output: Path, embedder: Embedder) -> int:
    """source の索引を写し、すべてのチャンクを embedder で埋め込み直して output に書く

    Returns:
        埋め込み直したチャンクの数

    Raises:
        FileExistsError: output がすでにある場合（作り直しには費用がかかるため上書きしない）
    """
    if output.exists():
        raise FileExistsError(f"出力先がすでにあります: {output}")

    # 途中で失敗したときに、古い埋め込みが混ざった索引を使わせないため、別名で作って最後に改名する
    working = output.with_name(f"{output.name}.partial")
    shutil.copyfile(source, working)
    try:
        conn = sqlite3.connect(working)
        try:
            rows = conn.execute("SELECT id, chunk_text FROM chunks ORDER BY id").fetchall()
            for start in range(0, len(rows), _BATCH_SIZE):
                batch = rows[start : start + _BATCH_SIZE]
                embeddings = await embedder.embed_batch([text for _, text in batch])
                conn.executemany(
                    "UPDATE chunks SET embedding = ? WHERE id = ?",
                    [
                        (_embedding_to_blob(embedding), chunk_id)
                        for (chunk_id, _), embedding in zip(batch, embeddings, strict=True)
                    ],
                )
            create_index_schema(conn, embedding_model=embedder.model)
            conn.commit()
        finally:
            conn.close()
        working.rename(output)
    finally:
        working.unlink(missing_ok=True)
    return len(rows)
