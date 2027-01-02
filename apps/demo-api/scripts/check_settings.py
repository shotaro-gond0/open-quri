"""pnpm dev の事前チェック: demo-api を起動できる設定と教材索引がそろっているかを確かめる

scripts/dev.sh が apps/demo-api で実行する。サーバと同じ AgentSettings と validate_settings で
環境変数と .env を読むので、.env の解釈（行末コメント・引用符など）がサーバと食い違わない。

そろっていれば LLM_PROVIDER の値を標準出力に出して 0 を返す。足りなければ、足りないものと
用意する方法を標準出力に出して 1 を返す。
"""

import sys
from pathlib import Path

# scripts/ から直接実行できるよう、apps/demo-api をパスに追加する
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import ValidationError  # noqa: E402

from src.config import AgentSettings  # noqa: E402
from src.main import validate_settings  # noqa: E402


def main() -> int:
    try:
        settings = AgentSettings()
    except ValidationError as e:
        for error in e.errors():
            field = ".".join(str(part) for part in error["loc"]).upper()
            print(f"{field}: {error['msg']}")
        return 1

    problems: list[str] = []
    try:
        validate_settings(settings)
    except RuntimeError as e:
        problems.append(str(e))
    index_path = Path(settings.index_db_path)
    if not index_path.is_file():
        problems.append(
            f"教材索引が見つかりません: {index_path.absolute()}"
            "（apps/demo-api/README.md の手順で生成）"
        )
    if problems:
        print("\n".join(problems))
        return 1
    print(settings.llm_provider)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
