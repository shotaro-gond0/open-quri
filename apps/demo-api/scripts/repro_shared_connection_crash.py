"""共有の索引接続への同時アクセスで demo-api が落ちる問題の再現スクリプト。

配布の index.sqlite や API キーは不要。合成データの索引を一時ディレクトリに作り、
connect_index() が返す共有接続に対して、キーワード検索とベクトル検索を
複数のスレッドから同時に呼び続ける（AI が検索ツールを並列に呼ぶのと同じ状況）。

落ちると Python の例外ではなくプロセスごと終了する（SIGSEGV、終了コード -11 / 139）ため、
負荷をかける処理は子プロセスで実行し、親プロセスが終了コードを集計する。

使い方（apps/demo-api で実行）:

    uv run python -m scripts.repro_shared_connection_crash              # そのままのコードで実行
    uv run python -m scripts.repro_shared_connection_crash --unlocked   # run_locked を無効化して実行

- 修正前のコード（run_locked がない）では、そのまま実行すれば再現するか確かめられる。
- 修正後のコードでは、--unlocked を付けると修正前と同じ状態になり、付けなければ落ちない。

落ちる確率は環境で変わる。落ちなければ --attempts や --threads を増やす。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import random
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from array import array
from pathlib import Path

from src.infrastructure import index_db
from src.infrastructure.index_db import EmbeddingModel, connect_index, create_index_schema

DIMENSIONS = 64
MODEL = EmbeddingModel(name="repro-fake", dimensions=DIMENSIONS)
WORDS = ["検索", "索引", "資料", "演習", "宿題", "提出", "締切", "手順", "課題", "講義"]


class FakeEmbedder:
    """文字列から決まるダミーの埋め込み（外部 API を使わない）"""

    @property
    def model(self) -> EmbeddingModel:
        return MODEL

    async def embed(self, text: str) -> list[float]:
        seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big")
        rng = random.Random(seed)
        return [rng.uniform(-1, 1) for _ in range(DIMENSIONS)]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed(t) for t in texts]


def build_synthetic_index(path: Path, *, blocks: int, chunks_per_block: int) -> None:
    rng = random.Random(0)
    conn = sqlite3.connect(path)
    create_index_schema(conn, embedding_model=MODEL)
    conn.execute("INSERT INTO courses (slug, title) VALUES ('demo', 'demo')")
    conn.execute("INSERT INTO lectures (course_slug, slug, title) VALUES ('demo', 'l1', 'l1')")
    material_ids = [str(uuid.UUID(int=rng.getrandbits(128))) for _ in range(20)]
    for i, mid in enumerate(material_ids):
        conn.execute(
            "INSERT INTO materials (id, course_slug, lecture_slug, title, file_name, position) "
            "VALUES (?, 'demo', 'l1', ?, ?, ?)",
            (mid, f"material {i}", f"m{i}.pdf", i),
        )
    for b in range(blocks):
        block_id = str(uuid.UUID(int=rng.getrandbits(128)))
        content = " ".join(rng.choice(WORDS) for _ in range(120))
        conn.execute(
            "INSERT INTO blocks (id, material_id, block_number, content, page_number) "
            "VALUES (?, ?, ?, ?, ?)",
            (block_id, material_ids[b % len(material_ids)], b, content, b + 1),
        )
        for c in range(chunks_per_block):
            embedding = array("f", (rng.uniform(-1, 1) for _ in range(DIMENSIONS))).tobytes()
            conn.execute(
                "INSERT INTO chunks (block_id, chunk_idx, chunk_text, embedding) "
                "VALUES (?, ?, ?, ?)",
                (block_id, c, content[:40], embedding),
            )
    conn.commit()
    conn.close()


async def hammer(conn: sqlite3.Connection, *, rounds: int, parallel: int) -> None:
    from src.infrastructure.retrieval.sqlite_retriever import (
        SqliteKeywordRetriever,
        SqliteVectorRetriever,
    )

    keyword = SqliteKeywordRetriever(conn, top_k=5)
    vector = SqliteVectorRetriever(conn, FakeEmbedder(), top_k=5)
    for r in range(rounds):
        tasks = []
        for p in range(parallel):
            tasks.append(keyword.search(f"{WORDS[(r + p) % len(WORDS)]} {WORDS[p % len(WORDS)]}"))
            tasks.append(vector.search(f"query {r} {p}"))
        await asyncio.gather(*tasks)


def worker(args: argparse.Namespace) -> int:
    if args.unlocked:
        # 修正後のコードで、修正前と同じ「ロックなし」の状態にする
        unlocked = lambda fn, *a: fn(*a)  # noqa: E731
        index_db.run_locked = unlocked
        from src.infrastructure.retrieval import sqlite_retriever

        sqlite_retriever.run_locked = unlocked
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "index.sqlite"
        build_synthetic_index(path, blocks=args.blocks, chunks_per_block=2)
        conn = connect_index(path)
        asyncio.run(hammer(conn, rounds=args.rounds, parallel=args.threads))
    print("worker finished without crashing")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--unlocked", action="store_true", help="run_locked を無効にする")
    parser.add_argument("--attempts", type=int, default=10, help="子プロセスの実行回数")
    parser.add_argument("--rounds", type=int, default=200, help="1 回の実行での検索ラウンド数")
    parser.add_argument(
        "--threads", type=int, default=4, help="1 ラウンドの並列数（検索 2 種 × N）"
    )
    parser.add_argument("--blocks", type=int, default=300, help="合成データのブロック数")
    parser.add_argument("--worker", action="store_true", help="（内部用）負荷をかける子プロセス")
    args = parser.parse_args()

    if args.worker:
        return worker(args)

    forwarded = [
        "--rounds", str(args.rounds), "--threads", str(args.threads), "--blocks", str(args.blocks),
    ]  # fmt: skip
    if args.unlocked:
        forwarded.append("--unlocked")
    has_lock = hasattr(index_db, "run_locked")
    print(
        f"run_locked の有無: {has_lock} / --unlocked: {args.unlocked} / "
        f"{args.attempts} 回実行（{args.rounds} ラウンド × 並列 {args.threads * 2}）"
    )
    crashes = 0
    for i in range(1, args.attempts + 1):
        proc = subprocess.run(
            [sys.executable, "-m", "scripts.repro_shared_connection_crash", "--worker", *forwarded],
            capture_output=True,
            text=True,
        )
        code = proc.returncode
        status = "OK" if code == 0 else f"異常終了 (終了コード {code})"
        if code < 0 or code >= 128:
            crashes += 1
            status += " ← プロセスが強制終了（SIGSEGV など）"
        elif code != 0:
            status += f"\n{proc.stderr[-500:]}"
        print(f"  試行 {i}: {status}")
    print(f"結果: {args.attempts} 回中 {crashes} 回、プロセスが強制終了した")
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
