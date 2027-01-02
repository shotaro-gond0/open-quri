# Quri Demo API

learning-app の動作確認用の簡易 API サーバ（受講者向け契約サブセット準拠・FastAPI）です。
教材の事前索引（`index.sqlite`）に対するローカル検索（キーワード + ベクトル）つきの
RAG チャットを、単体で動く形で提供します。

- 検索エンジン本体: [`packages/chat-core`](../../packages/chat-core)（`quri-chat-core`）
- 検索の実装: sqlite による `Retriever` 実装（このアプリの `src/infrastructure/retrieval/`）

## 必要なもの

- [uv](https://docs.astral.sh/uv/) 0.12.10 以降（`pnpm dev` の事前チェックは `uv run --no-build` で動かす。古い uv では
  チェックが失敗して MSW モックモードで起動するので、`uv self update` で更新する）
- 次のどちらかの API キー（チャット応答とクエリ埋め込みに使用。各自で用意）
  - OpenAI API キー（`LLM_PROVIDER=openai`。既定）
  - Gemini API キー（`LLM_PROVIDER=gemini`。[Google AI Studio](https://aistudio.google.com/apikey) の無料枠でよい。
    [Gemini（無料枠）で動かす](#gemini無料枠で動かす)を参照）
  - AWS の認証情報（`LLM_PROVIDER=bedrock`。[Amazon Bedrock で動かす](#amazon-bedrock-で動かす)を参照）

## セットアップ

```bash
cd apps/demo-api
uv sync --all-extras
```

## サーバの起動

教材索引（後述）を用意したうえで、環境変数を設定して起動します。

```bash
# .env または環境変数で設定
LLM_PROVIDER=openai                    # 既定値（openai、gemini、bedrock のどれか。チャット応答とクエリ埋め込みの提供元）
OPENAI_API_KEY=sk-...                  # LLM_PROVIDER=openai のとき必須
GEMINI_API_KEY=...                     # LLM_PROVIDER=gemini のとき必須
AWS_PROFILE=...                        # LLM_PROVIDER=bedrock のとき。空なら AWS の既定の順で認証情報を探す
AWS_REGION=us-east-1                   # 既定値（LLM_PROVIDER=bedrock のとき）
BEDROCK_EMBEDDING=titan                # 既定値（titan か nova。LLM_PROVIDER=bedrock のときの埋め込みモデル）
ANSWER_AGENT_MODEL_NAME=gpt-5.6-luna   # 必須（LLM_PROVIDER のモデル名。Gemini なら例: gemini-3.5-flash-lite）
INDEX_DB_PATH=data/index.sqlite        # 既定値
CHAT_DB_PATH=data/chat.sqlite          # 既定値（gitignore 済み・使い捨て）
MATERIALS_DIR=data/materials           # 既定値（教材ファイルの静的配信元）
PUBLIC_BASE_URL=http://localhost:8001  # 既定値（教材ファイルの配信 URL に使う）
CORS_ORIGINS=http://localhost:5173     # 既定値（learning-app の dev サーバ origin。複数はカンマ区切り）
QURI_TRACE=1                           # 任意（回答までの流れを書き出す。後述「トレースを読む」）
QURI_TRACE_FILE=data/traces.jsonl      # 既定値（トレースの書き出し先）

uv run uvicorn "src.main:create_app" --factory --reload --host 127.0.0.1 --port 8001
```

- `.env.example` を `.env` に写して値を入れると、上の設定をまとめて用意できます
  （`.env.example` では `QURI_TRACE=1` にしてあります）
- 必須設定や索引が欠けている場合は、設定方法を案内するエラーで起動に失敗します
- 索引を作った埋め込みモデルが `LLM_PROVIDER` の埋め込みモデルと違う場合も、両方のモデル名を示す
  エラーで起動に失敗します（[埋め込みモデルの照合](#埋め込みモデルの照合)）
- 会話履歴は `chat.sqlite` に保存されます。壊れた場合は削除すれば空の状態で再生成されます
- バージョン分岐導入前など、現行スキーマと互換性のない `chat.sqlite` は自動移行されません。
  エラーの案内に従って旧DBを削除し、demo-apiを再起動して空のDBを再生成してください

## トレースを読む

`QURI_TRACE=1` で起動すると、質問ごとに回答までの流れ（トレース）を、demo-api のターミナルと
`QURI_TRACE_FILE`（既定 `data/traces.jsonl`）に書き出します。未設定なら何も書き出しません。

ターミナルには、1 回の質問ぶんを区切りの中にまとめて出します。

```
--- trace ---
[question]    演習用のブランチを作り直したいときのコマンドを教えてください。
[tool call]   keyword_search(query="ブランチ 作り直す lec08")
[tool return] 5件
              c51d5265 第8回_演習資料       keyword 1.00  準備：lec08 ブランチを作る …
              …
[answer basis] grounded  申告 2 / 採用 1 / 外した 1
              S6  検索で返っていない ID
[citations]   第8回_演習資料
[answer]      1,234字  12.3秒  入力 8,123 / 出力 912 トークン
[versions]    model=gpt-5.6-luna  prompt=3f2a9c01d4e7
--- end trace ---
```

- `[tool call]` / `[tool return]`: AI が呼んだ検索のツールと検索語、返ったチャンク（ID の先頭 8 文字・
  教材名・検索の種類・スコア・本文の先頭）
- `[answer basis]`: AI が `record_answer_basis` で申告した回答の種類（answer_type）と、根拠に申告した
  チャンクの数・引用に採った数・外した数。外した ID は全桁と理由を出します
  - `検索で返っていない ID`（`not_returned`）: 申告の時点までに、その会話の検索で返っていない。
    AI が書いた参照番号（`S6` など）のまま出します
  - `表示可（visible）でない ID`（`not_visible`）: 返ってはいるが、受講者に出さない教材
  - AI が申告せずに答えたときは `申告なし` と出し、引用も出しません
- `[versions]`: 回答に使ったモデルと、システムプロンプトの版（全文の SHA-256 の先頭 12 文字）

JSONL には同じ中身を 1 回の質問につき 1 行で書きます。ターミナルに出ない回答の本文、
チャンク本文の先頭 120 文字、スレッドとシーケンスの ID、教材索引のパスと更新日時も入ります。
`answer_basis.declared` が `false` なら、AI は申告せずに答えています。システムプロンプトの全文は、
同じハッシュで初めて出たときだけ `data/prompts/<hash>.txt` に書きます。

`traces.jsonl` には質問の文面が入るため、コミットしないでください（`.gitignore` 済み）。

`jq` で分類したり数えたりできます。

```bash
# answer_type ごとの件数（申告しなかった回答は undeclared）
jq -s 'group_by(.answer_basis.answer_type // "undeclared")
  | map({answer_type: (.[0].answer_basis.answer_type // "undeclared"), count: length})' data/traces.jsonl

# 引用から外した ID がある質問の一覧
jq -c 'select((.answer_basis.rejected // []) | length > 0)
  | {ts, question, rejected: .answer_basis.rejected}' data/traces.jsonl

# システムプロンプトの版ごとの件数（変更の前後を比べる）
jq -s 'group_by(.versions.system_prompt_sha256)
  | map({prompt: .[0].versions.system_prompt_sha256, count: length})' data/traces.jsonl
```

## learning-app との接続

learning-app を**ローカル demo-api モード**（Auth0 なし・このサーバへ直接接続）で起動すると、
ブラウザから教材検索つきチャットを通しで試せます。

いちばん簡単なのはリポジトリルートの `pnpm dev` です。demo-api の前提
（`uv` / `LLM_PROVIDER` に対応する API キー / `ANSWER_AGENT_MODEL_NAME` / `INDEX_DB_PATH` の教材索引）が揃っていれば、
demo-api（`http://localhost:8001`）と learning-app（`http://localhost:5173`）を同時に起動し、
`VITE_API_BASE_URL=http://localhost:8001` を渡してローカル demo-api モードで繋ぎます
（揃っていなければ MSW モックモードにフォールバック）。手順の全体像はルートの
[`README.md`](../../README.md) を参照してください。

demo-api と learning-app を別々に起動したい場合:

```bash
# 1) このディレクトリで demo-api を起動（上記「サーバの起動」参照）
uv run uvicorn "src.main:create_app" --factory --reload --host 127.0.0.1 --port 8001

# 2) 別ターミナルで learning-app をローカル demo-api モードで起動
#    apps/learning-app/.env.local に VITE_AUTH0_* が残っていると Auth0 モードに
#    なるため、ローカル demo-api モードでは空にしておくこと。
cd ../learning-app
VITE_API_BASE_URL=http://localhost:8001 pnpm dev   # http://localhost:5173
```

接続まわりの要点:

- **CORS**: ブラウザは `http://localhost:5173` から `http://localhost:8001` へ直接アクセスします。
  demo-api は `CORS_ORIGINS`（既定 `http://localhost:5173`）の origin を許可します。learning-app を
  別ポートで動かす場合はその origin を `CORS_ORIGINS` に追加してください。
- **認証なしの単一ユーザー**: ローカル demo-api モードは Auth0 を使いません。`PUT /v1/users/me` は
  冪等な no-op で、固定の `external_id`（`00000000-0000-0000-0000-000000000001`）を含む 200 を返します。
  ユーザー設定（表示言語など）は `chat.sqlite` に単一ユーザー分だけ保存されます。
- **教材ファイルの配信**: 教材本文は `MATERIALS_DIR` から `GET /static/materials/<file>` で配信されます。
  検索対象に索引化できるのは `.txt` / `.md` のみですが、ビューア表示用のファイルとしては
  `manifest.json` の `file` に置いた任意形式が静的配信されます。
- **未提供の機能**: 以下は open-quri では提供しておらず、該当 API はスタブ応答または未実装になります。
  いずれも画面は壊れず（サイレント劣化）、それ以外の受講者向け機能は通しで動作します。
  - 理解度チェック（クイズ）… スタブ応答（`422` / 空）
  - 講師質問インボックス（`/v1/users/me/instructor-questions`）… 未実装（`404` → インボックス空表示）
  - 推薦トピック（`/v1/users/me/recommended-topics`）… 未実装（`404` → 推薦 pill / サジェスト非表示）

## 配布された教材索引（index.sqlite）を使う

教材索引（`index.sqlite`）と教材ファイルを**配布された場合**は、自分で索引を作る必要は
ありません。配布物は `apps/demo-api/data/` にそのまま展開できる構成で配られます。索引には
チャンクの埋め込みが含まれており、**検索はこの SQLite だけで完結します**（別途ベクトル
データベースは不要です）。

1. 配布された `data/` ディレクトリを `apps/demo-api/` に展開する。既定パス
   （`INDEX_DB_PATH=data/index.sqlite` / `MATERIALS_DIR=data/materials`）に一致するため、
   パス系の環境変数を設定する必要はありません。

   ```
   apps/demo-api/data/
   ├── index.sqlite          # 教材索引（メタデータ + 本文ブロック + 埋め込み）
   └── materials/            # 教材ファイル（PDF 等。索引の materials.file_name と同名）
       └── ...
   ```

2. `LLM_PROVIDER` と、それに対応する API キー、`ANSWER_AGENT_MODEL_NAME` を設定する
   （[サーバの起動](#サーバの起動)と同じ。API キーはクエリ埋め込みとチャット応答に使われます）。
   `LLM_PROVIDER` は、**配布された索引を作ったときと同じもの**にしてください。Gemini の埋め込みで
   作られた索引なら `LLM_PROVIDER=gemini`、OpenAI の埋め込みなら `LLM_PROVIDER=openai`（既定）です。
   違うと起動時にエラーになります（[埋め込みモデルの照合](#埋め込みモデルの照合)）。
3. [サーバの起動](#サーバの起動)の手順でサーバを起動し、learning-app から接続する。

```bash
# data/ を apps/demo-api/ に展開した状態で
uv run uvicorn "src.main:create_app" --factory --reload --host 127.0.0.1 --port 8001
```

- 配布された索引は**そのまま使えます**。`build_index.py` を実行する必要はありません
  （実行すると索引が作り直されます）。
- 索引は読み取り専用です。起動時に「教材索引のスキーマバージョンが一致しません」と出た
  場合は、この demo-api のバージョンに合う `index.sqlite` を配布元から取得し直してください。
- 教材ビューアでファイルが 404 になる場合は、`MATERIALS_DIR` 内のファイル名が索引の
  `materials.file_name` と一致しているか確認してください。
- `apps/demo-api/data/` は `.gitignore` 済みです。配布された `index.sqlite` や教材ファイルを置いても
  コミットされません。

## 教材索引（index.sqlite）の作り方

教材ディレクトリを用意し、`manifest.json` で構成を記述します。
対応形式はテキスト教材（`.txt` / `.md`）のみです
（PDF / ipynb の索引化は VLM OCR に依存するため未対応）。

```
data/materials/
├── manifest.json
├── nn.txt
└── prob.txt
```

`manifest.json` の例:

```json
{
  "courses": [
    {
      "slug": "ml-basics",
      "title": "機械学習入門",
      "lectures": [
        {
          "slug": "nn",
          "title": "ニューラルネットワーク",
          "materials": [
            { "title": "NN 講義ノート", "file": "nn.txt" },
            { "title": "非公開ドラフト", "file": "draft.txt", "visible": false }
          ]
        }
      ]
    }
  ]
}
```

- `file` は教材ディレクトリからの相対パス
- `visible: false` の教材は検索（LLM への文脈提供）には使われますが、
  受講者への出典表示には出ません（matsuolab/quri と同じ可視性セマンティクス）
- `google_drive_file_id`（任意）を付けると、その教材の閲覧画面に「Colab で開く」導線が出ます
  （`https://colab.research.google.com/drive/{id}` を新規タブで開く）

索引の生成（チャンクの埋め込みの生成に、`LLM_PROVIDER` に対応する API キーが必要です）:

```bash
# OpenAI の埋め込み（text-embedding-3-large・3072 次元）で作る
OPENAI_API_KEY=sk-... uv run python scripts/build_index.py \
  --materials-dir data/materials --output data/index.sqlite

# Gemini の埋め込み（gemini-embedding-001・768 次元）で作る
LLM_PROVIDER=gemini GEMINI_API_KEY=... uv run python scripts/build_index.py \
  --materials-dir data/materials --output data/index.sqlite
```

`LLM_PROVIDER` と API キーは、サーバと同じく環境変数か `.env` から読みます。索引には使った埋め込み
モデルが記録されるので、サーバは**索引を作ったときと同じ `LLM_PROVIDER`** で起動してください。

### 埋め込みモデルの照合

ベクトル検索は、質問の埋め込みと索引のチャンクの埋め込みを比べます。違うモデルの埋め込み同士は
比べても意味がないため、サーバは起動時に、索引に記録された埋め込みモデル（名前と次元数）が
`LLM_PROVIDER` の埋め込みモデルと同じかを確かめます。

| `LLM_PROVIDER` | チャット応答 | 質問と索引の埋め込み |
|---|---|---|
| `openai`（既定） | `ANSWER_AGENT_MODEL_NAME` の OpenAI モデル | `text-embedding-3-large`（3072 次元） |
| `gemini` | `ANSWER_AGENT_MODEL_NAME` の Gemini モデル | `gemini-embedding-001`（768 次元） |
| `bedrock`（`BEDROCK_EMBEDDING=titan`） | `ANSWER_AGENT_MODEL_NAME` の Bedrock モデル | `amazon.titan-embed-text-v2:0`（1024 次元） |
| `bedrock`（`BEDROCK_EMBEDDING=nova`） | `ANSWER_AGENT_MODEL_NAME` の Bedrock モデル | `amazon.nova-2-multimodal-embeddings-v1:0`（1024 次元） |

違う場合は、次のようなエラーで起動に失敗します。索引を作ったときと同じ `LLM_PROVIDER` で起動するか、
いまの `LLM_PROVIDER` で `build_index.py` を実行して索引を作り直してください。

```
教材索引の埋め込みモデルが、検索に使う埋め込みモデルと一致しません。
  索引を作ったモデル: text-embedding-3-large（3072 次元）
  検索に使うモデル:   gemini-embedding-001（768 次元）
```

## Amazon Bedrock で動かす

API キーの代わりに、AWS の認証情報を使います。使うモデルを呼び出せる権限が必要です。

1. `aws sso login --profile <プロファイル名>` などでログインする
2. `apps/demo-api/.env` に次を書く

   ```bash
   LLM_PROVIDER=bedrock
   AWS_PROFILE=<プロファイル名>
   ANSWER_AGENT_MODEL_NAME=amazon.nova-lite-v1:0
   ```

3. 索引の埋め込みを Bedrock のモデルで作り直す。教材ファイルがなくても、索引に入っている本文から作れる

   ```bash
   uv run python scripts/reembed_index.py \
     --source data/index.sqlite --output data/index.titan.sqlite
   ```

4. `.env` の `INDEX_DB_PATH` を、作った索引にして起動する

索引のすべての本文を Bedrock に送るので、費用がかかります。元の索引は変わりません。
ログインの期限が切れていると、サーバは起動時に案内を出して止まります。

Nova は、指示しても教材を検索せずに答えたり、思考の文を本文に書いたりします。そのため Bedrock のときだけ、
モデルを呼ぶ前に質問の文で必ず `keyword_search` と `vector_search` を動かし、行の先頭から始まる
`<thinking>` の文を回答から取り除きます（[`bedrock_chat.py`](src/infrastructure/bedrock_chat.py)）。
根拠は、`record_answer_basis` で申告させる代わりに、本文に参照番号（`[S1]` など）を書かせ、それを読み取って
引用にします。参照番号は画面に出しません。トレースの `answer` には、番号が付いたままの回答が残ります。
質問と関係のない検索結果を使わないための指示と、Quri 自身についての質問に答えるための説明も渡します。

会話の2回目以降の質問では、「それはなぜ？」のように前の会話に続く質問を、直近の3往復を使って単独で通じる
質問に書き直してから検索します（[`question_rewrite.py`](src/infrastructure/question_rewrite.py)）。書き直した文は
検索と、次に述べる見分けに使い、検索結果の直後に書き添えてモデルにも渡します。画面と会話の履歴の質問は変えません。トレースの
`vector_search` の引数には、書き直した文が残ります。

教材に答えがない質問には、モデルに答えさせず、「入力された内容は、教材で答えが確認できる質問では
ありませんでした。」で始まる決まった文を、出典なしで返します（[`answerability.py`](src/infrastructure/answerability.py)）。検索の直後に、同じモデルへ
次の3つを同時に尋ねて見分けます。

- 教材で調べるような質問か（お礼、言い直しの依頼、Quri 自身についての質問、前の会話がないと分からない質問は、
  ここで除く。AI 一般についての質問は、教材への質問とする）
- 聞かれたことを1つずつに分けたとき、検索した教材に、どれか1つでも答えがあるか
- 検索した教材から、答えになる文を引用できるか

教材への質問で、後の2つがどちらも「ない」のときだけ、決まった文を返します。一部だけ答えがあるときは、答えがある
部分だけをモデルに答えさせ、ない部分は「次の内容については、教材で答えを確認できませんでした。」で始まる文で、回答の最後に足します
（[`appended_response.py`](src/infrastructure/appended_response.py)）。モデルに書かせると、推測で埋めることがあるためです。後の2つのうち片方の応答を読み取れないときは、もう片方だけで決めます。
どちらも読み取れないときと、教材の検索に失敗したときは、そのままモデルに答えさせます。

モデルに答えさせるときは、検索結果の直後に、今答える質問、答え方、答える言語を書き添えます
（[`answer_reminder.py`](src/infrastructure/answer_reminder.py)）。教材への質問ではなく、答えになる文も引用できない
ときは、お礼や言い直しの依頼などとみなし、検索結果を使わずに応えるよう書き添えます。モデルの知識だけで答えないことも指示します。回答を囲む
余計なタグは、本文から取り除きます（[`answer_tags.py`](src/infrastructure/answer_tags.py)）。教材の検索に失敗したときは書き添えません。

見分けや書き直しの呼び出しが、回数の上限や混雑などの一時的な理由で
失敗したときは、1秒、2秒と待って2回までやり直します。それでも失敗したら、モデルに答えさせず、少し待ってから
質問し直すよう案内します。認証や設定の誤りなど、待っても直らない失敗は、ほかの失敗と同じエラーにします。

Nova Micro は答えがある質問も「ない」としやすいので、`ANSWER_AGENT_MODEL_NAME` には Nova Lite を使ってください。

## Gemini（無料枠）で動かす

OpenAI のキーがなくても、Google AI Studio の無料枠の Gemini API キーだけで動かせます。

1. [Google AI Studio](https://aistudio.google.com/apikey) で API キーを作る
2. `apps/demo-api/.env` に次を書く（`GEMINI_API_KEY` を環境変数で渡しているなら、その行は不要）

   ```bash
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=...
   ANSWER_AGENT_MODEL_NAME=gemini-3.5-flash-lite
   ```

3. Gemini の埋め込みで作った索引を用意する。配布された索引を使うか、
   [教材索引の作り方](#教材索引indexsqliteの作り方)に従って `.env` を書いたこのディレクトリで作る

   ```bash
   uv run python scripts/build_index.py --materials-dir data/materials --output data/index.sqlite
   ```

4. リポジトリルートで `pnpm dev` を実行する（または[サーバの起動](#サーバの起動)の手順で起動する）

### 無料枠の上限に達したとき

無料枠には 1 分あたり・1 日あたりの上限があります。上限の値は
[Gemini API のレート制限のページ](https://ai.google.dev/gemini-api/docs/rate-limits)で確認してください。
1 つの質問で、回答のモデルを検索ツールの呼び出しと回答の生成のために複数回（最大 10 回）、
埋め込みモデルを `vector_search` の呼び出しごとに 1 回呼ぶため、続けて質問すると早く上限に達します。

上限に達したときの表示と対処:

| どこで上限に達したか | 画面の表示 | サーバのログ |
|---|---|---|
| 回答のモデル | チャットに「AIの応答を生成できませんでした。しばらくしてからもう一度お試しください。」 | `LLM API エラー: status_code=429` |
| 質問の埋め込み | エラーは出ず、教材を検索できないまま回答が返る（キーワード検索の結果だけで答えることがある） | `vector_search 例外` と `429 RESOURCE_EXHAUSTED` |

- 1 分あたりの上限なら、1 分ほど待ってから送り直してください
- 1 日あたりの上限なら、上限が戻るまで待つか、別のモデル（`ANSWER_AGENT_MODEL_NAME`）を試してください。
  上限はモデルごとに決まっています
- 大きな教材の索引を作ると、埋め込みの上限に達して `build_index.py` が途中で止まることがあります。
  時間をおいて実行し直してください（索引は毎回作り直されます）

## 教材の差し替え

1. 教材ディレクトリの `.txt` / `.md` と `manifest.json` を編集する
2. `build_index.py` を再実行する（`index.sqlite` は毎回作り直されます）

索引のスキーマは migration を持ちません。スキーマバージョンが合わない・壊れた場合は
`index.sqlite` を削除して再生成してください。

## テスト・lint

```bash
uv run pytest
uv run ruff check --fix . && uv run ruff format .
```

テストはフェイク埋め込みとフェイクの Gemini API を使うため、API キーなしで実行できます。

## 構成

```
src/infrastructure/
  index_db.py                  # index.sqlite のスキーマ・接続
  trace_log.py                 # トレースのターミナル・JSONL への書き出し（QURI_TRACE=1）
  index_builder.py             # manifest + テキスト教材 → 索引生成
  chunking.py                  # チャンク分割（matsuolab/quri の pipeline のコピー、150/20 トークン）
  embeddings.py                # Embedder Protocol と OpenAI / Gemini 実装
  llm_provider.py              # LLM_PROVIDER ごとのチャットモデルと Embedder の組み立て
  retrieval/sqlite_retriever.py  # keyword / vector の Retriever 実装
scripts/build_index.py         # 索引ビルド CLI
scripts/check_settings.py      # pnpm dev の事前チェック（サーバと同じ設定の読み込みで、設定と索引を確かめる）
```

検索の挙動は matsuolab/quri の検索ツールに合わせています:

- keyword: トークン OR マッチ + ヒット数降順（ILIKE 互換の LIKE 検索）
- vector: コサイン類似度の総当たり、チャンク一致をブロック全文に展開（Small-to-Big）
- visible は検索層でフィルタしない（出典表示の境界はエンジン側）
- scope ヒット 0 件でも scope なしへのフォールバック検索はしない
