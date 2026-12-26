"""直す前と後で、変わってはいけない物（数字・日時・固有名詞・否定など）が壊れていないかを比べる。

（shoshukan-ja の corrector.py の抽出を写し、日時の書き方の揺れをそろえる所を足した）
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from collections import Counter

from .shadow import EMAIL_RE, FILENAME_RE, PLACEHOLDER_RE, URL_RE, quote_spans

NUMBER_RE = re.compile(r"\d+(?:[.,:/-]\d+)*%?")
KANJI_NUMBER_RE = re.compile(r"(?<![一-龥])[一二三四五六七八九十百千万億]+(?:つ|件|名|人|円|日|月|年|回|社|点|割|倍|週間|時間|分)")
LATIN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[.+#_-][A-Za-z0-9]+)*")
KATAKANA_RE = re.compile(r"[ァ-ヴー]{3,}")
COMPANY_RE = re.compile(r"(?:株式会社|合同会社|有限会社)[ァ-ヴー一-龥々A-Za-z0-9]{1,20}|[ァ-ヴー一-龥々A-Za-z0-9]{1,20}(?:株式会社|合同会社|有限会社)")
PERSON_RE = re.compile(r"([一-龥々]{1,4}?|[ァ-ヴー]{2,8})[ 　]?(?:部長|課長|係長|社長|所長|次長|主任)?(?:様|さん|氏|殿)")
NOT_NAMES = {"苦労", "疲", "客", "皆", "各位", "貴", "上", "仏", "神", "奥", "同", "多", "担当者", "担当", "貴社", "御社", "先方", "部長", "課長", "社長", "仕", "有", "王"}
NEGATION_RE = re.compile(
    r"(?<![少危切])[なね]い(?!しは|し[、。])|無い|なかった|なけれ|なく(?=[、。てなは]|\Z)|ません|(?<=[かさたなまらわべけせれめしじきぎ])ず(?=[、。に])"
    r"|[未不](?=[一-龥])|非(?!常)(?=[一-龥])")
# 形は否定でも、意味は謝罪・丁寧な問いかけ・決まり文句の物
POLITE_RE = re.compile(r"す[いみ]ません|申し訳(?:ござい|あり)ません|(?:ない|ません)でしょうか|ませんか|かもしれ(?:ない|ません)|に違いない|に過ぎない|不明(?:な)?点|少なく")
HOURS_RE = re.compile(r"(午前|午後)?(\d{1,2})時(?!間)(?:(\d{1,2})分|(半))?")
LABELS = {"number": "数字・日時", "url": "URL", "email": "メールアドレス", "placeholder": "差し込みの記号", "filename": "ファイル名",
          "quote": "「」の中", "latin": "英字の名称", "company": "会社名", "person": "人名", "katakana": "カタカナの語", "negation": "否定の数"}


def _hour(m: re.Match) -> str:
    hour = int(m.group(2)) + (12 if m.group(1) == "午後" and int(m.group(2)) < 12 else 0)
    return f" {hour}:{m.group(3) or ('30' if m.group(4) else '00')} ".replace(":0 ", ":00 ")


def _flat(text: str) -> str:
    """書き方の違いだけの物をそろえる。10月5日＝10/5、14時＝14:00、５＝5。"""
    t = unicodedata.normalize("NFKC", text)
    t = re.sub(r"(午前|午後)?(\d{1,2}):(\d{2})", lambda m: f"{int(m[2]) + (12 if m[1] == '午後' and int(m[2]) < 12 else 0)}:{m[3]}", t)
    t = HOURS_RE.sub(_hour, t)
    t = re.sub(r"(\d{4})年(\d{1,2})月(\d{1,2})日", r"\1/\2/\3 ", t)
    t = re.sub(r"(\d{1,2})月(\d{1,2})日", r"\1/\2 ", t)
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    return re.sub(r"(?<![\d/])0(\d)(?=/)|(?<=/)0(\d)(?!\d)", lambda m: m[1] or m[2], t)


def invariants(text: str) -> dict[str, list[str]]:
    flat = _flat(text)
    bare = URL_RE.sub(" ", EMAIL_RE.sub(" ", flat))
    return {
        "number": NUMBER_RE.findall(bare) + KANJI_NUMBER_RE.findall(text),
        "url": URL_RE.findall(text),
        "email": EMAIL_RE.findall(text),
        "placeholder": PLACEHOLDER_RE.findall(text),
        "filename": FILENAME_RE.findall(text),
        "quote": [text[s + 1:e - 1] for s, e in quote_spans(text)],
        "latin": LATIN_RE.findall(bare),
        "company": COMPANY_RE.findall(text),
        "person": sorted({m.group(1) for m in PERSON_RE.finditer(text)} - NOT_NAMES),
        "katakana": KATAKANA_RE.findall(unicodedata.normalize("NFKC", text)),
        "negation": [str(len(NEGATION_RE.findall(POLITE_RE.sub("", flat))))],
    }


# 数と単位、日付の語。同じ数が本文の別の所にもある時に、片方だけ消えた事を見つけるため、個数まで数える
VALUE_RE = re.compile(
    r"\d+(?:[.,:/-]\d+)*(?:%|(?:ヶ月|か月|カ月|営業日|週間|日間|時間|年間|人|名|つ|件|円|日|月|年|回|社|点|割|倍|分|時|通|枚|部|個|台|本|冊|種類|階|号|便)?)"
    r"|(?:再来|来|今|先|翌|毎)(?:週|月|年)|(?:明後|明|昨|本|今|翌|前|当|即)日|(?:月|年度?|週)(?:末|明け|初め|始)|年内|年始|[上中下]旬"
    r"|[月火水木金土日]曜日?|(?<=[（(])[月火水木金土日](?=[）)])|午前中?|午後|正午|夕方|今朝|今晩")
_DIGITS = {c: str(i) for i, c in enumerate("一二三四五六七八九十", 1)}
_SAME = {"名": "人", "か月": "ヶ月", "カ月": "ヶ月"}


def values(text: str) -> Counter:
    """数字・日時の一覧と個数。「一つ」と「1つ」、「2名」と「2人」は同じ物として数える。"""
    flat = re.sub(r"([一二三四五六七八九十])(?=つ|件|名|人(?!様の)|点|社|回目|か月|ヶ月|週間)(?<![一-龥][一二三四五六七八九十])", lambda m: _DIGITS[m[1]], _flat(text))
    flat = URL_RE.sub(" ", EMAIL_RE.sub(" ", flat)).replace("今日", "本日")
    out: Counter = Counter()
    for v in VALUE_RE.findall(flat):
        for a, b in _SAME.items():
            v = v.removesuffix(a) + b if v.endswith(a) else v
        out[re.sub(r"曜日?$", "", v)] += 1
    return out


def values_changed(old: str, new: str) -> str:
    """直しの前後で、消えたか増えた数字・日時の説明。変わらなければ空。"""
    a, b = values(old), values(new)
    lost, added = (a - b).elements(), (b - a).elements()
    lost, added = "・".join(dict.fromkeys(lost)), "・".join(dict.fromkeys(added))
    return f"数字・日時が変わる（消えた：{lost or 'なし'}／増えた：{added or 'なし'}）" if lost or added else ""


def _cut(text: str, spans) -> str:
    for s, e in sorted(spans, reverse=True):
        text = text[:s] + text[e:]
    return text


def negation_flipped(old: str, new: str) -> bool:
    """「できません」→「できます」のように、同じ事の否定だけが変わったか。別の言い方に替えた物と、消した物は当たらない。"""
    count = lambda t: len(NEGATION_RE.findall(POLITE_RE.sub("", t)))
    if not new or count(old) == count(new):
        return False
    words = lambda t: set(re.findall(r"[一-龥々ァ-ヴーA-Za-z]", re.sub(r"[未不非無]", "", t))) - set("負担手間数")
    a, b = sorted((words(old), words(new)), key=len)
    if a:
        return a <= b
    bare = [NEGATION_RE.sub("", t) for t in (old, new)]
    return difflib.SequenceMatcher(None, *bare).ratio() >= 0.6


def compare(before: str, after: str, fmt: str = "text", negation: bool = True) -> list[dict]:
    """壊れた物の一覧。空なら合格。

    level が broken の物は、消えたか増えた値。confirm の物は、否定の数が変わった所で、意味が逆になっていないかを読んで確かめる。
    直す前の文で指摘された所（社内の言葉や、消してよい一文）は、数字と URL などを除いて、比べる対象から外す。
    """
    from .engine import check

    flagged = [(f.start, f.end) for f in check(before, fmt) if f.end - f.start <= 40]
    a, b, a_cut, b_cut = invariants(before), invariants(after), invariants(_cut(before, flagged)), None
    b_cut = invariants(_cut(after, [(f.start, f.end) for f in check(after, fmt) if f.end - f.start <= 40]))
    problems = []
    for kind, old in a.items():
        level, added = "broken", []
        if kind == "negation":
            if not negation or a_cut[kind] == b_cut[kind] or old == b[kind]:
                continue
            lost, added, level = old, b[kind], "confirm"
        elif kind in ("person", "company", "quote", "katakana"):
            lost = [x for x in dict.fromkeys(a_cut[kind]) if x not in after]
            if kind in ("person", "company"):
                added = [x for x in dict.fromkeys(b[kind]) if x not in before]
        elif kind == "latin":
            lost = [x for x in dict.fromkeys(a_cut[kind]) if x not in b[kind]]
            added = [x for x in dict.fromkeys(b[kind]) if x not in old]
        else:
            lost = [x for x in dict.fromkeys(old) if x not in b[kind]]
            added = [x for x in dict.fromkeys(b[kind]) if x not in old]
        if lost or added:
            problems.append({"kind": kind, "label": LABELS[kind], "level": level, "lost": lost, "added": added})
    if not any(p["kind"] == "number" for p in problems):
        # 「3件」が残っていても「3名」が消えていれば、確かめる物として出す
        old_v, new_v = values(before), values(after)
        lost, added = [v for v in old_v if v not in new_v], [v for v in new_v if v not in old_v]
        if lost or added:
            problems.append({"kind": "number", "label": LABELS["number"], "level": "confirm", "lost": lost, "added": added})
    return problems
