"""触れてはいけない所を隠した「影」を作る。

検査は原文でなく影に対して行う。影は原文と同じ長さで、引用・URL・コードなどを
私用領域の1文字に置き換えてある。長さが同じなので、影での位置がそのまま原文の位置になる。
（shoshukan-ja の engine.py から写し、要る所だけに縮めた）
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

MASK = "\ue000"  # 引用・URL・コードなど
MARK = "\ue001"  # <b> や ** などの文中の飾り

FORMATS = ("text", "markdown", "html")
EXT_FORMAT = {".md": "markdown", ".markdown": "markdown", ".html": "html", ".htm": "html"}
FILE_EXT = "xlsx|xlsm|xls|csv|tsv|docx|doc|pptx|ppt|pdf|zip|txt|md|json|ya?ml|html?|png|jpe?g|gif|svg|mp4|mp3|py|js|ts|css|xml"

URL_RE = re.compile(r"(?:https?|ftp)://[!-;=?-~一-鿿]+")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]*\}\}|\$\{[^{}\n]*\}|\{[^{}\n\x22':;]{1,40}\}|%[sd]")
# かぎ括弧でない引用符。中にかぎ括弧がある時は、かぎ括弧の対応を見るために隠さない
OTHER_QUOTE_RE = re.compile(r"“[^“”「」『』\n]{1,200}”|〝[^〝〟〞「」『』\n]{1,200}[〟〞]|《[^《》「」『』\n]{1,100}》|\"[^\"「」『』\n]{1,200}\"")
FILENAME_RE = re.compile(rf"[^\s「」『』（）()、。：:\"'<>|{MASK}{MARK}]+\.(?:{FILE_EXT})(?![A-Za-z0-9])", re.I)
FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\2[`~]*[ \t]*$|\Z)", re.S | re.M)
INLINE_CODE_RE = re.compile(r"(`+)(?!`)[^\n]*?[^`\n]\1(?!`)")
TAG_RE = re.compile(r"""</?([A-Za-z][\w-]*)(?:"[^"]*"|'[^']*'|[^'">])*>""")
INLINE_TAGS = {"a", "b", "strong", "span", "em", "i", "mark", "small", "u", "sub", "sup", "label"}
BULLET_RE = re.compile(r"^[ \t　]*(?:(?:#{1,6}|[-*+]|\d+[.)．）])[ \t　]+|[・■□●○◆◇▼▶※][ \t　]*)+", re.M)
# 相手の文の引き写し：行頭の > と、転送・返信の見出しより後ろ
REPLY_RE = re.compile(r"^[ \t]*[>＞][^\n]*$|^-{3,}[ \t]*(?:Original Message|Forwarded message|元のメッセージ|転送メッセージ)[^\n]*\n.*\Z", re.M | re.S | re.I)
IGNORE_RE = re.compile(r"kotobazukai-ignore-start.*?(?:kotobazukai-ignore-end|\Z)|^[^\n]*kotobazukai-ignore-line[^\n]*$", re.S | re.M)


@dataclass
class Shadow:
    source: str
    text: str   # 言葉のルールが見る影。箇条書きの記号や ** も隠してある
    marks: str  # 記号のルールが見る影。引用・URL などだけを隠してある


def detect_format(path: str | None) -> str:
    return EXT_FORMAT.get(Path(path).suffix.lower(), "text") if path else "text"


def quote_spans(text: str) -> list[tuple[int, int]]:
    """対応の取れた「」『』の、いちばん外側の範囲。空行をまたぐ物と400字を超える物は引用とみなさない。"""
    pairs, stack, spans = {"「": "」", "『": "』"}, [], []
    for i, ch in enumerate(text):
        if ch in pairs:
            stack.append((pairs[ch], i))
        elif ch in pairs.values() and stack and stack[-1][0] == ch:
            start = stack.pop()[1]
            if i - start <= 400 and "\n\n" not in text[start:i]:
                spans.append((start, i + 1))
    outer: list[tuple[int, int]] = []
    for s, e in sorted(spans, key=lambda x: (x[0], -x[1])):
        if not outer or s >= outer[-1][1]:
            outer.append((s, e))
    return outer


class _Canvas:
    def __init__(self, text: str):
        self.chars = list(text)

    @property
    def text(self) -> str:
        return "".join(self.chars)

    def fill(self, start: int, end: int, char: str) -> None:
        for i in range(start, end):
            if self.chars[i] != "\n":
                self.chars[i] = char

    def mask(self, pattern: re.Pattern, char: str = MASK) -> None:
        for m in pattern.finditer(self.text):
            self.fill(m.start(), m.end(), char)


def build_shadow(text: str, fmt: str = "text", protect: tuple[str, ...] | list[str] = ()) -> Shadow:
    c = _Canvas(text)
    c.mask(IGNORE_RE, "\n")
    if fmt == "html":
        c.mask(re.compile(r"<!--.*?-->|<(style|script)\b.*?</\1>", re.S | re.I), "\n")
        c.mask(re.compile(r"<code\b[^>]*>.*?</code>", re.S | re.I))
    if fmt == "markdown":
        c.mask(re.compile(r"\A---\n.*?\n---(?=\n|\Z)", re.S), "\n")
        c.mask(re.compile(r"<!--.*?-->", re.S), "\n")
    if fmt != "html":
        c.mask(FENCE_RE, "\n")
        c.mask(INLINE_CODE_RE)
    if fmt == "markdown":
        c.mask(re.compile(r"(?<=\])\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"))
    if fmt != "text":
        for m in TAG_RE.finditer(c.text):
            c.fill(m.start(), m.end(), MARK if m.group(1).lower() in INLINE_TAGS else "\n")
    if fmt == "text":
        c.mask(REPLY_RE, "\n")
    elif fmt == "markdown":
        c.mask(re.compile(r"^[ \t]*>[^\n]*$", re.M), "\n")
    for s, e in quote_spans(c.text):
        c.fill(s, e, MASK)
    c.mask(OTHER_QUOTE_RE)
    for pattern in (URL_RE, EMAIL_RE, PLACEHOLDER_RE, FILENAME_RE, *(re.compile(re.escape(w)) for w in protect)):
        c.mask(pattern)
    marks = c.text
    if fmt == "markdown":
        c.mask(re.compile(r"\|"), "\n")
    c.mask(BULLET_RE, "\n")
    c.mask(re.compile(r"[【】]"), "\n")
    c.mask(re.compile(r"\*\*|__"), MARK)
    return Shadow(text, c.text, marks)
