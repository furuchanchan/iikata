"""ルールの読み込みと適用。"""
from __future__ import annotations

import re
import tomllib
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from .shadow import MARK, MASK, Shadow, build_shadow

RULES_DIR = Path(__file__).parent / "rules"
SEVERITIES = ("warn", "error")
AUDIENCES = ("auto", "external", "internal")

SURNAMES = "佐藤|鈴木|高橋|田中|伊藤|渡辺|山本|中村|小林|加藤|吉田|山田|佐々木|山口|松本|井上|木村|林|斎藤|清水|山崎|森|池田|橋本|阿部|石川|山下|中島|石井|小川|前田|岡田|長谷川|藤田|後藤|近藤|村上|遠藤|青木|坂本|斉藤|福田|太田|西村|藤井|金子|岡本|藤原|三浦|中野|中川|原田|松田|竹内|小野|田村|中山|和田|石田|森田|上田|原|内田|柴田|酒井|宮崎|横山|高木|安藤|宮本|大野|小島|谷口|今井|工藤|高田|増田|丸山|杉山|村田|大塚|新井|小山|平野|藤本|河野|上野|野口|武田|松井|千葉|菅原|岩崎|久保|木下|佐野|野村|松尾|菊地|市川|杉本|古川|大西|島田|水野|桜井|渡部|吉川|山内|西田|飯田|菊池|西川|小松|北村|安田|五十嵐|川口|平田|関|中田|久保田|服部|東|岩田|土屋|川崎|福島|本田|辻|樋口|秋山|田口|永井|山中|中西|吉村|川上|石原|大橋|松岡|馬場|浜田|森本|星野|矢野|浅野|大久保|吉岡|荒木|黒田"
_OWN_STAFF = "担当者?|責任者|社長|部長|課長|工場長|所長|店長|係長|主任|社員|職員|スタッフ|チーム|営業|技術者"
_OTHERS = "上司|恩師|先生|父|母|家族|友人|知人|創業者|様|さん|客|方|先|株主|会員|利用|ユーザ|来場|読者|受講|患者|生徒|参加者|講師|顧問|[をにへでも]"
# 書いた順に置き換える。ほかのマクロを使う物を先に置く
MACROS = {
    # 自分側の人が主語。「弊社の新製品は（お客様が）ご覧に」のように、「は」「も」は目的の物にも付くので、人だと分かる時だけにする
    "<<SELF>>": f"<<ME>>(?:(?:(?:の|(?=[一-龥]))(?!(?:(?!が)[^、。\\n]){{0,10}}(?:{_OTHERS}))[^、。\\nがは「]{{1,10}})?が"
                f"|(?:の?(?:[^、。\\nがはもを「]{{0,8}}(?:{_OWN_STAFF})(?:の[一-龥々]{{1,3}})?|<<SUR>>)|(?<=の)[一-龥々]{{1,3}})?(?:は|も))",
    # 敬語の「ご」。「いちご」「りんご」などの終わりの字と、「田中さんご〜」は除く
    "<<GO>>": "(?<!りん)(?<!いち)(?<!たま)(?<!だん)(?<!さん)(?<!あな)(?<!物か)ご",
    "<<SUR>>": f"(?:{SURNAMES})",
    "<<K>>": "[一-龥々]",
    "<<OWN>>": "(?:弊社|小社|私ども|わたくしども|手前ども)",
    # 主語と動詞のあいだに置ける語。動詞の活用（〜する・〜した）が入ると主語が変わるので、名詞と助詞だけにする
    "<<GAP>>": "(?:[一-龥々ァ-ヴーA-Za-z0-9０-９]|(?<=[一-龥々ァ-ヴーA-Za-z0-9０-９])(?:を|に|へ|から|まで|で|の|と)|[おご](?=[一-龥])|(?:流れ|打ち合わせ|見積もり|手続き|取り組み)[をにへでのと]|お[一-龥][ぁ-ん]{1,2}に(?=[いお])|(?:そちら|こちら)(?:へ|に)|すべて|改めて|あらためて|先に|すぐに|後ほど|のちほど|すでに|、){0,24}?",
    "<<ME>>": "(?:弊社|小社|私ども|わたくしども|手前ども|(?<![一-龥])私|わたくし|(?<![ごぁ-ん一-龥])担当の(?=[一-龥]{1,3}(?:が|は)))",
    "<<YOU>>": "(?:(?:貴社|御社)(?:の[^、。\\n「」はがを]{1,12}?)?|貴校|貴院|お客様|皆様|(?<=[一-龥ァ-ヴーA-Za-z])様)(?:ご本人|ご自身)?",
    "<<END>>": "(?=[ \t　]*(?:[。、！!？?\n]|\\Z|が、|ので|ため|けれ|と(?:の|聞|伺)))",
    "<<BOL>>": f"(?<![^\n{MARK}])",
    "<<EOL>>": f"(?=[ \t　]*(?:[\n{MARK}]|\\Z))",
}

# 社外に出す文の手がかりと、社内の文の手がかり。どちらも無い時は、社外に出す文として見る
EXTERNAL_RE = re.compile(
    r"貴社|御社|弊社|小社|貴校|貴院|貴団体|お世話になって|平素|拝啓|謹啓|お取引|御中|お客様各位"
    r"|(?m:^[^\n。、]{0,30}[一-龥ァ-ヴー](?:[ 　]?様)[ \t　]*$)")
INTERNAL_RE = re.compile(
    r"お疲れ(?:様|さま)|(?m:^(?:社員|従業員|関係)?(?:者)?(?:各位|の?皆さん|のみなさん))|(?m:^[^\n。]{0,12}(?:部|課|室|チーム)の?(?:各位|皆さん|みなさん))"
    r"|(?m:^[^\n。、]{1,8}(?:さん|部長|課長|係長|主任)(?:、|[ \t　]*$))|(?<=[一-龥ァ-ヴー])さん(?=[、がはにのもと])|社内報|就業規則|全社員|社員の皆")
MAIL_RE = re.compile(
    r"(?m)^(?:件名|Subject|宛先)[ 　]*[:：]|お世話になって(?:お|い)|平素(?:は|より)|^(?:拝啓|謹啓)"
    r"|^[^\n。、]{0,30}[一-龥ァ-ヴー](?:[ 　]?様)[ \t　]*$")


@dataclass
class Finding:
    rule: str
    name: str
    severity: str
    start: int
    end: int
    line: int
    column: int
    text: str
    reason: str
    ok_when: str = ""
    suggestion: str = ""
    replacement: str | None = None  # text の代わりに、そのまま入れられる形。無ければ、人か AI が考える
    source: str = "tool"            # tool＝辞書、ai＝言語モデルの読み
    question: dict | None = None    # 答え漏れの時だけ。相手のメールの中の、質問の字と位置

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "question" or v}


@dataclass
class Context:
    """本文から読み取った、文書の種類。"""
    external: bool  # 社外に出す文
    letter: bool    # 相手のいる文（メール・チャット）。広告や説明書と分ける
    mail: bool
    chat: bool = False  # チャットだと分かっている時。感嘆符と絵文字を1つなら見逃す

    @classmethod
    def of(cls, shadow: Shadow, audience: str = "auto", mail: bool | None = None) -> "Context":
        outside, inside = bool(EXTERNAL_RE.search(shadow.text)), bool(INTERNAL_RE.search(shadow.text))
        # 両方の手がかりがある時は、「貴社」「お世話になっております」など社外の手がかりを優先する
        external = audience == "external" or (audience == "auto" and (outside or not inside))
        is_mail = bool(MAIL_RE.search(shadow.marks)) if mail is None else mail
        return cls(external, outside or inside or is_mail, is_mail, mail is False)


@dataclass
class Rule:
    id: str
    name: str
    severity: str
    reason: str
    ok_when: str = ""
    suggestion: str = ""
    context: str = ""  # external＝社外に出す文だけ、letter＝相手のいる文だけ。空ならいつも
    patterns: list[tuple[re.Pattern, str | None]] = field(default_factory=list)
    allow: re.Pattern | None = None
    check: str = ""  # checks.py の関数の名前。正規表現で書けない物だけ
    bad: list[str] = field(default_factory=list)
    good: list[str] = field(default_factory=list)


def _compile(pattern: str) -> re.Pattern:
    for key, value in MACROS.items():
        pattern = pattern.replace(key, value)
    return re.compile(pattern)


@lru_cache(maxsize=None)
def load_rules() -> tuple[Rule, ...]:
    rules = []
    for path in sorted(RULES_DIR.glob("*.toml")):
        for d in tomllib.loads(path.read_text("utf-8"))["rule"]:
            d["patterns"] = [(_compile(p[0]), p[1] if len(p) > 1 else None) for p in d.pop("find", [])]
            d["allow"] = _compile(d["allow"]) if d.get("allow") else None
            rules.append(Rule(**d))
    # 同じ所に2つ当たったら、重い方・先に書いた方を残す
    return tuple(sorted(rules, key=lambda r: r.severity != "error"))


def _pattern_hits(rule: Rule, shadow: str):
    allowed = [a.span() for a in rule.allow.finditer(shadow)] if rule.allow else []
    for pattern, template in rule.patterns:
        for m in pattern.finditer(shadow):
            if m.end() == m.start() or any(s < m.end() and m.start() < e for s, e in allowed):
                continue
            yield m.start(), m.end(), (f"「{m.expand(template)}」" if template is not None else ""), ""


def check(text: str, fmt: str = "text", audience: str = "auto", protect: tuple[str, ...] | list[str] = (),
          disable: tuple[str, ...] | list[str] = (), mail: bool | None = None) -> list[Finding]:
    from . import checks

    shadow = build_shadow(text, fmt, protect)
    ctx = Context.of(shadow, audience, mail)
    findings: list[Finding] = []
    taken: list[tuple[int, int]] = []
    for rule in load_rules():
        if rule.id in disable or (rule.context and not getattr(ctx, rule.context)):
            continue
        hits = checks.run(rule.check, shadow, ctx, fmt) if rule.check else _pattern_hits(rule, shadow.text)
        for s, e, suggestion, note in sorted(hits):
            if any(s < te and ts < e for ts, te in taken):
                continue
            taken.append((s, e))
            if MASK in suggestion or MARK in suggestion:
                suggestion = ""
            line = text.count("\n", 0, s) + 1
            column = s - (text.rfind("\n", 0, s) + 1) + 1
            findings.append(Finding(rule.id, rule.name, rule.severity, s, e, line, column, text[s:e],
                                    rule.reason + note, rule.ok_when, suggestion or rule.suggestion,
                                    suggestion[1:-1] if suggestion.startswith("「") and suggestion.endswith("」") else None))
    return sorted(findings, key=lambda f: (f.start, f.end))
