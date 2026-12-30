"""教材ファイルなしで、索引の埋め込みだけを作り直す CLI

使い方（apps/demo-api から）:

    LLM_PROVIDER=bedrock AWS_PROFILE=... uv run python scripts/reembed_index.py \\
        --source data/index.sqlite --output data/index.titan.sqlite

LLM_PROVIDER と認証情報は、サーバと同じく環境変数か .env から読む。元の索引は変えない。
すべてのチャンクの本文を LLM_PROVIDER の提供元に送るので、費用がかかる。
"""

import argparse
import asyncio
import sys
from pathlib import Path

# scripts/ から直接実行できるよう、apps/demo-api をパスに追加する
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import AgentSettings  # noqa: E402
from src.infrastructure.index_reembedder import reembed_index  # noqa: E402
from src.infrastructure.llm_provider import create_llm_provider  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="索引の埋め込みだけを作り直す")
    parser.add_argument("--source", type=Path, required=True, help="元の index.sqlite")
    parser.add_argument("--output", type=Path, required=True, help="作る索引のパス")
    args = parser.parse_args()

    try:
        embedder = create_llm_provider(AgentSettings()).create_embedder()
        count = asyncio.run(reembed_index(args.source, args.output, embedder))
    except (RuntimeError, FileExistsError, FileNotFoundError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    print(
        f"埋め込みを作り直しました: {args.output}\n"
        f"  埋め込み: {embedder.model.name}（{embedder.model.dimensions} 次元）\n"
        f"  chunks:   {count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
