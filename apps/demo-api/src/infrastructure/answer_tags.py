"""回答全体を囲むタグと、質問の写しを、本文から取り除く

Nova は、書かないよう指示しても、回答を <answer>〜</answer> で囲んだり、先頭に <question>質問</question> を
写したりすることがある。説明やコードの例に書かれたタグを消さないよう、回答の先頭にあるものだけを対象にする。
"""

_ANSWER_START = "<answer>"
_ANSWER_END = "</answer>"
_QUESTION_START = "<question>"
_QUESTION_END = "</question>"


class AnswerTagFilter:
    """文字が流れてくる順に、先頭の質問の写しと、回答を囲むタグを取り除く"""

    def __init__(self) -> None:
        self._pending = ""
        self._at_start = True
        # 取り除いたタグの後ろの空白と改行も取り除く
        self._removed = False
        # 先頭で <answer> を取り除いたので、対になる </answer> も取り除く
        self._in_answer = False

    def feed(self, text: str) -> str:
        self._pending += text
        if self._at_start:
            self._remove_leading_tags()
        if self._at_start:
            return ""  # 続きが届くまで、本文かどうか分からない
        if self._in_answer:
            return self._take_answer()
        output, self._pending = self._pending, ""
        return output

    def finish(self) -> str:
        """文字の流れの終わりに、判断を待っていた文字を返す"""
        head = self._pending.lstrip()
        return (
            head.removeprefix(_QUESTION_START)
            if head.startswith(_QUESTION_START)
            else self._pending
        )

    def _remove_leading_tags(self) -> None:
        head = self._pending.lstrip()
        if head.startswith(_QUESTION_START):
            _, end, rest = head.partition(_QUESTION_END)
            if not end:
                return
            self._removed = True
            head = rest.lstrip()
        if head.startswith(_ANSWER_START):
            self._removed = self._in_answer = True
            head = head[len(_ANSWER_START) :].lstrip()
        if self._removed:
            self._pending = head
        # <answer> の後は、続く文字がそのまま本文になる
        waiting = () if self._in_answer else (_ANSWER_START, _QUESTION_START)
        self._at_start = not head or any(tag.startswith(head) for tag in waiting)

    def _take_answer(self) -> str:
        """</answer> の手前までを取り出す。途中まで届いた </answer> は、続きが届くまで残す"""
        before, end, after = self._pending.partition(_ANSWER_END)
        if end:
            self._pending = ""
            self._in_answer = False
            return before + after
        kept = next(
            (n for n in range(len(_ANSWER_END) - 1, 0, -1) if before.endswith(_ANSWER_END[:n])), 0
        )
        self._pending = before[len(before) - kept :]
        return before[: len(before) - kept]
