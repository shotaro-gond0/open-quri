"""RAG評価用の質問セットを順に実行し、人が判定できる Markdown を質問ごとに書き出す

data/rag-eval-questions.md の表（# | 質問 | 正解 | 根拠資料）を読み、質問ごとに新しいスレッドで
demo-api の POST /v1/chat に送る。回答（SSE）、サーバのコンソールに出る trace、traces.jsonl の
記録を集めて、`q01.md` … と `index.md`（一覧）を出力ディレクトリに書く。

標準ライブラリだけで動く。実行は apps/demo-api で:

    uv run python -m scripts.run_eval                 # サーバを起動して全問を実行
    uv run python -m scripts.run_eval --only 1 4 7    # 一部の質問だけ
    uv run python -m scripts.run_eval --base-url http://127.0.0.1:8001 \\
        --trace-file data/traces.jsonl                # 起動済みのサーバに接続（コンソール trace は取れない）

サーバを自分で起動する既定の動作では、LLM のキーなど必要な設定を .env か環境変数に用意しておく。
出力先の既定は data/eval_runs/<日時>/（data/ は .gitignore 済み。質問と回答が入るためコミットしない）。
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS = APP_DIR / "data" / "rag-eval-questions.md"
DEFAULT_INDEX_DB = APP_DIR / "data" / "index.sqlite"
DEFAULT_COURSE_SLUG = "aie-2026"
TRACE_START = "--- trace ---"
TRACE_END = "--- end trace ---"


@dataclass(frozen=True)
class Question:
    number: int
    text: str
    expected: str
    sources: str


@dataclass
class ChatResult:
    thread_id: str | None = None
    answer: str = ""
    reasoning: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    elapsed_s: float = 0.0
    attempts: int = 1
    failed_attempts: list[str] = field(default_factory=list)


def parse_questions(path: Path) -> list[Question]:
    """Markdown の表から質問を読む。1 列目が数字の行だけを対象にする"""
    questions: list[Question] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0].isdigit():
            continue
        questions.append(
            Question(
                number=int(cells[0]),
                text=cells[1],
                expected=cells[2] if len(cells) > 2 else "",
                sources=cells[3] if len(cells) > 3 else "",
            )
        )
    return questions


class ConsoleCapture:
    """起動したサーバの標準出力を読み続け、trace のブロックを順に取り出す"""

    def __init__(self, stream, log_path: Path | None = None) -> None:
        self._log_file = log_path.open("w", encoding="utf-8") if log_path else None
        self._lines: list[str] = []
        self._blocks: list[str] = []
        self._current: list[str] | None = None
        self._cond = threading.Condition()
        self.full_log: list[str] = []
        self._thread = threading.Thread(target=self._read, args=(stream,), daemon=True)
        self._thread.start()

    def _read(self, stream) -> None:
        for raw in stream:
            line = raw.rstrip("\n")
            with self._cond:
                self.full_log.append(line)
                if self._log_file:
                    self._log_file.write(line + "\n")
                    self._log_file.flush()
                if line.strip() == TRACE_START:
                    self._current = [line]
                elif self._current is not None:
                    self._current.append(line)
                    if line.strip() == TRACE_END:
                        self._blocks.append("\n".join(self._current))
                        self._current = None
                        self._cond.notify_all()

    def block_count(self) -> int:
        with self._cond:
            return len(self._blocks)

    def wait_for_block(self, index: int, timeout: float) -> str | None:
        """index 番目（0 始まり）の trace ブロックが出るまで待つ"""
        deadline = time.monotonic() + timeout
        with self._cond:
            while len(self._blocks) <= index:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._cond.wait(remaining)
            return self._blocks[index]


def http_get_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def start_server(
    port: int, trace_file: Path, log_path: Path
) -> tuple[subprocess.Popen, ConsoleCapture]:
    env = {
        **os.environ,
        "QURI_TRACE": "1",
        "QURI_TRACE_FILE": str(trace_file),
        "PYTHONUNBUFFERED": "1",
    }
    process = subprocess.Popen(
        [
            "uv",
            "run",
            "uvicorn",
            "src.main:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=APP_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    return process, ConsoleCapture(process.stdout, log_path)


def wait_until_healthy(base_url: str, process: subprocess.Popen | None, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"サーバが起動に失敗しました（終了コード {process.returncode}）")
        if http_get_ok(f"{base_url}/health"):
            return
        time.sleep(0.5)
    raise RuntimeError(f"{timeout:.0f}秒待ってもサーバが応答しません: {base_url}/health")


def ask(base_url: str, question: str, course_slug: str | None, timeout: float) -> ChatResult:
    """POST /v1/chat に新しいスレッドで質問し、SSE を読み切る"""
    body: dict = {"message": question, "request_token": str(uuid.uuid4())}
    if course_slug:
        body["scope"] = {"type": "course", "course_slug": course_slug}
    request = urllib.request.Request(
        f"{base_url}/v1/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        method="POST",
    )
    result = ChatResult()
    tool_by_id: dict[str, dict] = {}
    started = time.monotonic()
    finished = False
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            for raw in response:
                line = raw.decode("utf-8").rstrip("\n")
                if not line.startswith("data:"):
                    continue
                payload = line[len("data:") :].strip()
                if payload == "[DONE]":
                    finished = True
                    break
                try:
                    event = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                _apply_event(event, result, tool_by_id)
    except urllib.error.HTTPError as error:
        result.errors.append(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:500]}")
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        result.errors.append(f"接続エラー: {error}")
    if not finished and not result.errors:
        result.errors.append(
            "ストリームが [DONE] の前に途切れました（サーバが落ちた可能性があります）"
        )
    result.elapsed_s = time.monotonic() - started
    return result


def _apply_event(event: dict, result: ChatResult, tool_by_id: dict[str, dict]) -> None:
    kind = event.get("type")
    if kind == "data-thread":
        result.thread_id = (event.get("data") or {}).get("threadId")
    elif kind == "text-delta":
        result.answer += event.get("delta", "")
    elif kind == "reasoning-delta":
        result.reasoning += event.get("delta", "")
    elif kind == "tool-input-available":
        call = {"name": event.get("toolName"), "input": event.get("input"), "output": None}
        tool_by_id[event.get("toolCallId", "")] = call
        result.tool_calls.append(call)
    elif kind == "tool-output-available":
        call = tool_by_id.get(event.get("toolCallId", ""))
        if call is not None:
            call["output"] = event.get("output")
    elif kind == "source-document":
        result.sources.append(event)
    elif kind == "error":
        result.errors.append(f"{event.get('errorCode')}: {event.get('errorText')}")


def read_trace_records(trace_file: Path | None, offset: int) -> tuple[list[dict], int]:
    """traces.jsonl の offset 以降を読み、(記録, 新しい offset) を返す"""
    if trace_file is None or not trace_file.exists():
        return [], offset
    with trace_file.open("rb") as file:
        file.seek(offset)
        data = file.read()
    records = []
    for line in data.decode("utf-8", "replace").splitlines():
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return records, offset + len(data)


def lookup_blocks(index_db: Path, block_ids: list[str]) -> dict[str, dict]:
    """教材索引から、ブロック ID ごとの資料名・ページ・本文を引く（読み取り専用）"""
    if not block_ids or not index_db.exists():
        return {}
    marks = ",".join("?" * len(block_ids))
    query = (
        "SELECT b.id, m.title, m.file_name, b.page_number, b.content FROM blocks b "
        f"JOIN materials m ON m.id = b.material_id WHERE b.id IN ({marks})"
    )
    try:
        with sqlite3.connect(f"file:{index_db}?mode=ro", uri=True) as conn:
            rows = conn.execute(query, block_ids).fetchall()
    except sqlite3.Error:
        return {}
    return {
        row[0]: {"title": row[1], "file_name": row[2], "page": row[3], "content": row[4]}
        for row in rows
    }


def _final_reference_ids(records: list[dict]) -> list[str]:
    """最終的に参照されたブロック ID。引用（citations）を優先し、なければ採用された根拠"""
    if not records:
        return []
    record = records[-1]
    ids = [c["block_id"] for c in record.get("citations", [])]
    if not ids:
        ids = list((record.get("answer_basis") or {}).get("accepted_ids", []))
    return list(dict.fromkeys(ids))


def _fence(text: str, lang: str = "") -> str:
    fence = "```"
    while fence in text:
        fence += "`"
    return f"{fence}{lang}\n{text}\n{fence}"


def _json_block(value) -> str:
    return _fence(json.dumps(value, ensure_ascii=False, indent=2), "json")


def render_markdown(
    question: Question,
    result: ChatResult,
    console: str | None,
    records: list[dict],
    note: str,
    blocks: dict[str, dict],
) -> str:
    lines = [f"# Q{question.number}. {question.text}", ""]
    lines += [
        "## 判定",
        "",
        "| 判定（○・△・×） | 一言メモ |",
        "|---|---|",
        "| | |",
        "",
        "## 期待される答え",
        "",
        question.expected or "（未記載）",
        "",
        f"根拠資料: {question.sources or '（未記載）'}",
        "",
        "## RAGの回答",
        "",
    ]
    lines.append(result.answer.strip() or "（回答なし）")
    lines.append("")
    if result.errors:
        lines += ["### エラー", ""] + [f"- {error}" for error in result.errors] + [""]

    lines += ["## コンソール出力の trace", ""]
    if console:
        lines += [_fence(console), ""]
    else:
        lines += [note or "（取得できませんでした）", ""]

    lines += ["## 最終的に参照されたドキュメント", ""]
    reference_ids = _final_reference_ids(records)
    if reference_ids:
        for number, block_id in enumerate(reference_ids, start=1):
            block = blocks.get(block_id)
            if block is None:
                lines += [
                    f"### {number}. （索引に見つかりません）",
                    "",
                    f"- ブロックID: {block_id}",
                    "",
                ]
                continue
            page = f" p.{block['page']}" if block["page"] is not None else ""
            lines += [
                f"### {number}. {block['title']}{page}",
                "",
                f"- ファイル: {block['file_name']}",
                f"- ブロックID: {block_id}",
                "",
                _fence(block["content"]),
                "",
            ]
    elif result.sources:
        lines.append("（traces.jsonl が無いため、SSE の引用情報のみ）")
        lines.append("")
        for source in result.sources:
            title = source.get("title") or source.get("sourceId") or "(不明)"
            lines.append(f"- {title}")
        lines.append("")
    else:
        lines += ["なし", ""]

    if records:
        record = records[-1]
        lines += ["## 検索の詳細（traces.jsonl）", ""]
        for call in record.get("tool_calls", []):
            args = json.dumps(call.get("args", {}), ensure_ascii=False)
            lines.append(f"### {call.get('name')} {args}")
            lines += ["", "| 資料 | 種類 | スコア | 本文の先頭 |", "|---|---|---|---|"]
            for hit in call.get("results", []):
                excerpt = " ".join(hit.get("excerpt", "").split()).replace("|", "\\|")
                lines.append(
                    f"| {hit.get('title')} | {hit.get('retrieval_source')} | "
                    f"{hit.get('score', 0):.2f} | {excerpt} |"
                )
            lines.append("")
        lines += ["### 回答の根拠申告", "", _json_block(record.get("answer_basis")), ""]
        lines += [
            "### 使用バージョン・消費",
            "",
            _json_block(
                {
                    "versions": record.get("versions"),
                    "elapsed_s": record.get("elapsed_s"),
                    "usage": record.get("usage"),
                }
            ),
            "",
        ]
    elif result.tool_calls:
        lines += ["## ツール呼び出し（SSE）", "", _json_block(result.tool_calls), ""]

    lines += [
        "---",
        f"実行: 所要 {result.elapsed_s:.1f} 秒 / thread_id: {result.thread_id or '-'}",
        f"試行回数: {result.attempts}",
    ]
    lines += [f"- 失敗した試行 {n}: {error}" for n, error in enumerate(result.failed_attempts, 1)]
    lines.append("")
    return "\n".join(lines)


def render_index(rows: list[tuple[Question, ChatResult, int | None]], meta: dict) -> str:
    lines = [
        "# RAG評価 実行結果",
        "",
        f"- 実行日時: {meta['started']}",
        f"- 接続先: {meta['base_url']}",
        f"- 質問ファイル: {meta['questions']}",
        "",
        "| # | 質問 | 回答の先頭 | 所要(秒) | 判定 |",
        "|---|---|---|---|---|",
    ]
    for question, result, _ in rows:
        head = " ".join(result.answer.split())[:60].replace("|", "\\|")
        if result.errors:
            head = "【エラー】" + result.errors[0][:50].replace("|", "\\|")
        link = f"[{question.text}](q{question.number:02d}.md)"
        lines.append(f"| {question.number} | {link} | {head} | {result.elapsed_s:.1f} | |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG評価の質問を順に実行して Markdown に書き出す")
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS, help="質問の Markdown")
    parser.add_argument("--only", type=int, nargs="+", help="実行する質問番号（省略で全問）")
    parser.add_argument("--out-dir", type=Path, help="出力先（既定: data/eval_runs/<日時>）")
    parser.add_argument(
        "--base-url", help="起動済みサーバの URL。省略するとこのスクリプトが起動する"
    )
    parser.add_argument("--port", type=int, default=8011, help="自分で起動するときのポート")
    parser.add_argument("--trace-file", type=Path, help="--base-url 使用時の traces.jsonl の場所")
    parser.add_argument("--index-db", type=Path, default=DEFAULT_INDEX_DB, help="教材索引の場所")
    parser.add_argument("--course", default=DEFAULT_COURSE_SLUG, help="検索範囲のコース slug")
    parser.add_argument("--no-scope", action="store_true", help="スコープを指定しない")
    parser.add_argument("--interval", type=float, default=5, help="質問と質問の間の待ち時間（秒）")
    parser.add_argument("--trace-wait", type=float, default=20, help="trace の回収を待つ最大秒数")
    parser.add_argument("--retries", type=int, default=3, help="エラー時のリトライ最大回数")
    parser.add_argument("--retry-wait", type=float, default=10, help="リトライ前の待ち時間（秒）")
    parser.add_argument("--timeout", type=float, default=180, help="1 問あたりの待ち時間（秒）")
    args = parser.parse_args()

    questions = parse_questions(args.questions)
    if args.only:
        questions = [q for q in questions if q.number in set(args.only)]
    if not questions:
        print(f"質問が読み取れませんでした: {args.questions}", file=sys.stderr)
        return 1

    started = datetime.now()
    run_dir = args.out_dir or APP_DIR / "data" / "eval_runs" / started.strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    process: subprocess.Popen | None = None
    console: ConsoleCapture | None = None
    if args.base_url:
        base_url = args.base_url.rstrip("/")
        trace_file = args.trace_file
    else:
        base_url = f"http://127.0.0.1:{args.port}"
        trace_file = run_dir / "traces.jsonl"
        process, console = start_server(args.port, trace_file, run_dir / "server.log")

    rows: list[tuple[Question, ChatResult, int | None]] = []
    try:
        wait_until_healthy(base_url, process, timeout=90)
        offset = trace_file.stat().st_size if trace_file and trace_file.exists() else 0
        for position, question in enumerate(questions):
            if position > 0 and args.interval > 0:
                time.sleep(args.interval)
            print(f"[Q{question.number}] {question.text}", flush=True)
            failed: list[str] = []
            for attempt in range(1, args.retries + 2):
                block_index = console.block_count() if console else 0
                result = ask(
                    base_url, question.text, None if args.no_scope else args.course, args.timeout
                )
                # 失敗した試行では trace は出ないことが多いので、長くは待たない
                wait = 1 if result.errors else args.trace_wait
                console_text = (
                    console.wait_for_block(block_index, timeout=wait) if console else None
                )
                records, offset = read_trace_records(trace_file, offset)
                if not result.errors or attempt > args.retries:
                    break
                if process is not None and process.poll() is not None:
                    tail = "\n".join(console.full_log[-15:]) if console else ""
                    raise RuntimeError(
                        f"サーバが終了しました（終了コード {process.returncode}）。"
                        f"Q{question.number} の実行中です。ログ末尾:\n{tail}"
                    )
                failed.append(result.errors[0][:200])
                print(
                    f"    エラー: {result.errors[0][:80]} -> {args.retry_wait:.0f}秒後にリトライ "
                    f"({attempt}/{args.retries})",
                    flush=True,
                )
                time.sleep(args.retry_wait)
            result.attempts = len(failed) + 1
            result.failed_attempts = failed
            note = (
                "（起動済みサーバに接続したため、コンソール出力は収集できません。"
                "このスクリプトにサーバを起動させると収集できます）"
                if console is None
                else "（trace が出力されませんでした。QURI_TRACE=1 とエラーを確認してください）"
            )
            blocks = lookup_blocks(args.index_db, _final_reference_ids(records))
            markdown = render_markdown(question, result, console_text, records, note, blocks)
            (run_dir / f"q{question.number:02d}.md").write_text(markdown, encoding="utf-8")
            rows.append((question, result, None))
            status = "エラー" if result.errors else f"{result.elapsed_s:.1f}秒"
            print(f"    -> q{question.number:02d}.md ({status})", flush=True)
    except RuntimeError as error:
        print(f"エラー: {error}", file=sys.stderr)
        if console:
            print("\n".join(console.full_log[-30:]), file=sys.stderr)
        return 1
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

    meta = {
        "started": started.isoformat(timespec="seconds"),
        "base_url": base_url,
        "questions": str(args.questions),
    }
    (run_dir / "index.md").write_text(render_index(rows, meta), encoding="utf-8")
    print(f"出力先: {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
