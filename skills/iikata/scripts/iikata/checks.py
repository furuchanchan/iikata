"""正規表現1本では書けないルール。どれも (始まり, 終わり, 直し例, 理由への追記) を返す。"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date

from . import hanzi
from .shadow import MARK, MASK, Shadow, build_shadow, quote_spans

EMOJI = "\U0001f300-\U0001faff✅❌❎✨❗❓⭐⚠⚡❤"
EMOJI_RE = re.compile(rf"[{EMOJI}]️?")
FACE_RE = re.compile(r"[（(]笑[）)]|[（(](?:\^[\^_o-]*\^|T_T|;_;|>_<)[^）)\n]{0,3}[）)]|m[（(]_ ?_[）)]m")
REQUEST_END_RE = re.compile(r"(?:ください(?:ませ|ますよう[^。\n]*)?|幸い(?:です|でございます|に存じます)|幸甚(?:です|に存じます)|お願い(?:でき|いた|致|申し|し)[^。\n]*|(?:ます|ません)(?:でしょうか|か)|存じます|(?:助かり|ありがたく存じ)ます)[ 　]*$")
_NOT_ASK = r"(?!、?(?:誠に|大変|まことに|本当に)?(?:ありがと|感謝)|まし|ます(?:ので|が|。|よ)|ない(?:方|場合|時|際)|る)"
TASK_RE = re.compile(
    rf"(?:[おご][^、。\n\s]{{1,8}}?|[一-龥]{{2}}|て|で)(?:いただ|頂)(?:き{_NOT_ASK}|け{_NOT_ASK}|いて、|きたく|く(?:よう|とともに|と同時に))"
    r"|(?:[おご][^、。\n\s]{1,8}?|て|で)(?:ください|下さい|くださ[るい])|て(?:もらえ|もらって|ほしい|欲しい)|(?:いただい|頂い)た(?:うえ|上)で|(?:のうえ|の上)、|(?:を|も)お願い")
JOIN_RE = re.compile(r"あわせて|併せて|加えて|さらに|また、|とともに|と同時に|それと")
APOLOGY_RE = re.compile(r"(?:申し訳(?:ござい|あり|御座い)ません(?:でした)?|お詫び(?:を)?(?:申し上げ|いたし|致し)ます|失礼(?:いた|致)しました)[^。\n]{0,3}$")
SORRY_RE = re.compile(r"(?:申し訳(?:ござい|あり|御座い)ません(?:でした)?|お詫び(?:を)?(?:申し上げ|いたし|致し)ます)$")
THANKS_RE = re.compile(r"(?:ありがとうござい(?:ます|ました)|感謝(?:申し上げ|いたし|致し)ます|(?:お礼|御礼)(?:を)?申し上げます)[ 　]*$")
MINOR_APOLOGY_RE = re.compile(r"(?:返信|返事|連絡|回答)が(?:大変)?(?:遅|おそ)")
SPECIFIC_THANKS_RE = re.compile(r"ご?指摘|お?知らせ|ご?連絡|お問い合わせ|ご?報告")
APOLOGY_SUBJECT_RE = re.compile(r"(?m)^件名[ 　]*[:：][^\n]*(?:お詫び|辞退|キャンセル|取り?消し|中止|お断り)")
CLOSING_RE = re.compile(r"よろしく|宜しく|お願い(?:申し|いた|致|し)|お付き合い")
ASK_DATE_RE = re.compile(
    r"(?:ご都合|都合)の(?:よ[いろ]し?い?|良い|いい|つく)[^。\n]{0,14}?(?:日程|日時|お?日にち|日|時間帯?|タイミング|候補)(?!がござ|があり|があれ)[^。\n]{0,12}?(?:お知らせ|お聞かせ|ご教示|ご?連絡|お送り|ご提示|教えて|ご指定)[^。\n]{0,6}"
    r"|ご(?:希望の(?:日程|日時|日)|予定)を[^。\n]{0,6}(?:お聞かせ|お知らせ|ご教示|ご連絡|教えて)[^。\n]{0,8}"
    r"|ご都合を(?:お聞かせ|お知らせ|ご教示|ご連絡|教えて)[^。\n]{0,8}"
    r"|ご?(?:訪問|来社|参加|対応|面談)(?:が)?(?:可能|でき|いただけ)[^。\n]{0,4}(?:日|日時|時間帯?|日程)を[^。\n]{0,14}(?:お聞かせ|お知らせ|ご教示|ご連絡|教えて|挙げて)[^。\n]{0,8}"
    r"|ご都合(?:は|のほどは)、?(?:いかが|どう)[^。\n]{0,8}"
    r"|(?:空いて(?:いる|る)|参加(?:可能|できる)な?)(?:日|時間帯?|日程|日時)を[^。\n]{0,10}?(?:教えて|お知らせ|連絡)[^。\n]{0,8}"
    r"|(?:いつ(?:頃|ごろ)?|何日(?:頃|ごろ)?)(?:が|なら|でしたら)[^。\n]{0,10}?(?:よろしい|ご都合|都合|空いて|いい|良い|お?時間が)[^。\n]{0,10}?(?:でしょうか|ですか|ますか)"
    r"|(?:日程|日時)(?:は|に関しては|については)[^。\n]{0,6}?(?:お任せ|お まかせ|おまかせ)[^。\n]{0,8}"
    r"|(?:当方|弊社|こちら|私)は[^。\n]{0,6}いつでも(?:大丈夫|結構|構いません|かまいません|問題|空いて|よい|良い)[^。\n]{0,6}")
DATE_RE = re.compile(r"\d{1,2}[ ]?月[ ]?\d{1,2}[ ]?日|\d{1,2}[/／]\d{1,2}|(?<![\d年月])\d{1,2}日(?!以内|間|前|後|程度|ほど)|[（(][月火水木金土日][）)]|[月火水木金土日]曜")
DEADLINE_RE = re.compile(r"(?:[ 　]*[（(][^）)\n]{1,4}[）)])?[ 　]*(?:\d{1,2}[時:：]\d{0,2}分?)?[ 　]*(?:まで|中に|締|必着|付|の(?!午|\d|いずれ|どちら))")
MD_RULES = (
    ("太字の記号", re.compile(r"\*\*[^*\n]+\*\*|(?<![*\d])\*\*(?=[一-龥ぁ-んァ-ヴ「【])|__(?=[一-龥ぁ-んァ-ヴ])[^_\n]+__")),
    ("斜体の記号", re.compile(r"(?<![*\d])\*(?=[一-龥ぁ-んァ-ヴA-Za-z])[^*\n]{1,30}\*(?![*\d])")),
    ("取り消し線の記号", re.compile(r"~~[^~\n]+~~")),
    ("見出しの記号", re.compile(r"^#{1,6} (?=\S)|^#{2,6}(?=[^#\s])", re.M)),
    ("箇条書きの記号", re.compile(r"^[ \t]*\* (?=\S)", re.M)),
    ("表の記号", re.compile(r"^\|?[ ]*:?-{3,}:?[ ]*\|[-| :]*$|^\|[^\n]+\|[ ]*$", re.M)),
    ("リンクの記号", re.compile(rf"\[[^\]\n]+\]\({MASK}+\)")),
    ("区切りの記号", re.compile(r"(?<=\n\n)(?:---|\*\*\*)(?=\n\n)")),
    ("コードの記号", re.compile(r"(?<!`)`[^`\n]*[ぁ-んァ-ヴ一-龥][^`\n]*`(?!`)|^```[a-z]*$", re.M)),
)


def _sentences(text: str):
    """文の範囲。行の折り返しではつなげ、句点・空行・箇条書きで切る。"""
    for m in re.finditer(r"(?:[^。！？!?\n]|\n(?![\s\n]|\Z))+", text):
        body = m.group()
        lead = len(body) - len(body.lstrip())
        if body.strip():
            yield m.start() + lead, m.start() + len(body.rstrip()), body.strip()


def foreign_kanji(shadow: Shadow, ctx, fmt):
    for s, e, ja, certain in hanzi.find(shadow.text, shadow.source):
        if certain:
            yield s, e, f"「{ja}」" if ja else "", ""


def maybe_foreign_kanji(shadow: Shadow, ctx, fmt):
    # 「」だけの直し例は自動で当たるので、文の形にする
    for s, e, ja, certain in hanzi.find(shadow.text, shadow.source):
        if not certain:
            yield s, e, f"日本語の語なら「{ja}」" if ja else "", ""


SCRIPT = "[가-힣ᄀ-ᇿА-Яа-яёЁก-๛؀-ۿ]"


def _is_script(ch: str) -> bool:
    return bool(re.match(SCRIPT, ch))


def _scripts(shadow: Shadow):
    """(始まり, 終わり, 断定できるか)。断定するのは、敬語の形に両側から挟まれた語と、文字化けの記号だけ。"""
    ja = "ぁ-んァ-ヴー一-龥"
    certain = not hanzi.shows_foreign_text(shadow.source, _is_script)
    # 「삼성전자の方」のような外国の会社名は正しい書き方なので、日本語の語の一部として使われている形だけを見る
    pattern = (rf"�+|(?<=ご){SCRIPT}+|(?<=(?<!な)お){SCRIPT}+|{SCRIPT}+(?=(?:し[まてたな]|する|され|でき|いた[しだ]|くださ|下さ))"
               rf"|(?<=[一-龥]){SCRIPT}(?=[{ja}])|(?<=[{ja}]){SCRIPT}(?=[一-龥])")
    for m in re.finditer(pattern, shadow.text):
        polite = hanzi.POLITE_BEFORE_RE.search(shadow.text[:m.start()]) and hanzi.POLITE_AFTER_RE.match(shadow.text, m.end())
        yield m.start(), m.end(), bool(certain and (polite or m.group()[0] == "�"))


def foreign_script(shadow: Shadow, ctx, fmt):
    for s, e, certain in _scripts(shadow):
        if certain:
            yield s, e, "", ""


def maybe_foreign_script(shadow: Shadow, ctx, fmt):
    for s, e, certain in _scripts(shadow):
        if not certain:
            yield s, e, "", ""


def uncertain_letters(text: str, fmt: str = "text") -> Counter:
    """外国語の表記かもしれず、直しで変えてはいけない字の数。"""
    shadow = build_shadow(text, fmt)
    sure = [(s, e) for s, e, *_ in [*foreign_kanji(shadow, None, fmt), *foreign_script(shadow, None, fmt)]]
    out = Counter(c for i, c in enumerate(text) if (hanzi.is_foreign(c) or _is_script(c)) and not any(s <= i < e for s, e in sure))
    out.update(text[s:e] for s, e, *_ in maybe_foreign_kanji(shadow, None, fmt))
    return out


def markdown_residue(shadow: Shadow, ctx, fmt):
    if fmt != "text":
        return
    for label, pattern in MD_RULES:
        # コードの記号は、影では隠れているので原文で見る
        for m in pattern.finditer(shadow.source if label == "コードの記号" else shadow.marks):
            yield m.start(), m.end(), "", f"（{label}）"


def unbalanced_quote(shadow: Shadow, ctx, fmt):
    # 段落をまたぐ引用があるので、文書の全体で対になっていれば正しい
    # 「（「）」のように、記号そのものを示している所は数えない
    marks = re.sub(r"(?<=[（(])[「」『』](?=[）)])", MASK, shadow.marks)
    pairs = [(o, c) for o, c in ("「」", "『』") if not _balanced(marks, o, c)]
    for block in re.finditer(r"(?:[^\n]|\n(?!\n))+", marks):
        for o, c in pairs:
            stack = []
            for m in re.finditer(f"[{o}{c}]", block.group()):
                if m.group() == o:
                    stack.append(m.start())
                elif stack:
                    stack.pop()
                else:
                    yield block.start() + m.start(), block.start() + m.end(), "", ""
            for i in stack:
                # 長い引用で、段落ごとに「を付け、最後だけ閉じる書き方
                if not marks[block.start():block.start() + i].strip() and re.match(rf"\n\s*{o}[^{c}]*{c}。?\s*(?:\n|\Z)", shadow.source[block.end():]):
                    continue
                yield block.start() + i, block.start() + i + 1, "", ""


def _balanced(text: str, o: str, c: str) -> bool:
    depth = 0
    for m in re.finditer(f"[{o}{c}]", text):
        depth += 1 if m.group() == o else -1
        if depth not in (0, 1):  # 閉じ忘れが2つ重なって数だけ合う形は、対と見ない
            return False
    return depth == 0


def exclamation(shadow: Shadow, ctx, fmt):
    # 人が書いたメールでは、ふつうの感嘆符はよく使われる。重ねた時と、お詫びの文にある時だけを見る
    hits = list(re.finditer(r"(?<=[ぁ-んァ-ヴー一-龥）)」])[！!]+", shadow.marks))
    double = [m for m in hits if len(m.group()) > 1]
    if hits and ctx.external and not ctx.chat and any(SORRY_RE.search(x[2]) for x in _sentences(shadow.text)):
        yield hits[0].start(), hits[0].end(), "「。」", f"（お詫びの文の感嘆符、{len(hits)}か所）"
    elif double and ctx.external:
        yield double[0].start(), double[0].end(), "「。」", f"（重ねた感嘆符、{len(double)}か所）"


def emoji(shadow: Shadow, ctx, fmt):
    hits = sorted([*EMOJI_RE.finditer(shadow.marks), *FACE_RE.finditer(shadow.marks)], key=lambda m: m.start())
    lead = re.findall(rf"(?m)^[ \t　]*(?:[-*・][ \t]*|#+[ ]*|\*\*)?[{EMOJI}]", shadow.marks)
    if hits and ((ctx.external and not ctx.chat) or len(lead) >= 2):
        yield hits[0].start(), hits[0].end(), "", f"（{len(hits)}か所）"


# 名前を示す「」。後ろに来る語（画面・ボタンなど）か、中身の終わり（〜書・〜表など）で見分ける
QUOTE_NAME_AFTER_RE = re.compile(r"、?「|、?と「|は、|です|と(?:い|記|書|入|表|選|呼|の|あ|し|申|伺|聞|お)|、?(?:ボタン|画面|欄|タブ|メニュー|シート|フォルダ|プラン|ページ|機能|アプリ|サービス|ファイル|コース|システム)|の(?:ボタン|画面|欄|項目|シート|件|資料|提案|見積|導入)|[（(]|を(?:押|選|開|クリック|添付|送付|お送り|ご覧|参照|ご参照)|から")
QUOTE_NAME_RE = re.compile(r"[A-Za-z0-9０-９_]|(?:書|表|届|票|帳|簿|案|版|編|会|室|館|店|部|課|便|号|一覧|申請|設定|保存|送信|登録|確認|手引き|マニュアル|資料|規程|規約|ログイン|アンケート|セミナー|フェア|ガイド|プラン|リスト)$")


COMMON_KATAKANA = {"スピード", "コスト", "サポート", "スムーズ", "シンプル", "メリット", "ポイント", "チャンス", "チャレンジ", "アイデア", "ノウハウ", "コスト削減"}


def quote_overuse(shadow: Shadow, ctx, fmt):
    text = shadow.source
    spans = []
    for s, e in quote_spans(text):
        inner = text[s + 1:e - 1]
        if not inner or len(inner) > 10 or re.search(r"[。、\n！？!?]|様", inner):
            continue
        if QUOTE_NAME_AFTER_RE.match(text, e) or QUOTE_NAME_RE.search(inner) or re.search(r"」[、と]?$", text[:s]):
            continue
        if re.search(r"[ァ-ヴー]{3,}", inner) and inner not in COMMON_KATAKANA:  # 製品やサービスの名前
            continue
        spans.append((s, e, inner))
    if len({x[2] for x in spans}) >= 3:
        for s, e, inner in spans:
            yield s, e, f"「{inner}」を、かぎ括弧の無い形にする", ""


def _mix(shadow: Shadow, a: str, b: str):
    """2つの呼び方が混ざっている時、少ない方の最初の1か所を返す。同じ数なら、書面でふつう使う a にそろえる。"""
    pos = {w: [m.start() for m in re.finditer(w + "(?![殿比])", shadow.text)]  # 御社殿（神社の建物）、当社比
           for w in (a, b)}
    if not pos[a] or not pos[b]:
        return
    # 呼び方の使い分けを説明している文は対象にしない
    if re.search(rf"(?:{a}|{b})[^。\n]{{0,12}}(?:書き言葉|話し言葉|使い分け|口頭|書面で)|(?:書き言葉|話し言葉|口頭|書面で)[^。\n]{{0,12}}(?:{a}|{b})", shadow.text):
        return
    minor, major = sorted((a, b), key=lambda w: (len(pos[w]), w == a))
    s = pos[minor][0]
    line = shadow.text.count("\n", 0, pos[major][0]) + 1
    yield s, s + len(minor), f"「{major}」", f"（{major}：{len(pos[major])}か所・最初は{line}行目、{minor}：{len(pos[minor])}か所）"


def mixed_your_company(shadow: Shadow, ctx, fmt):
    yield from _mix(shadow, "貴社", "御社")


def mixed_our_company(shadow: Shadow, ctx, fmt):
    if ctx.external:
        yield from _mix(shadow, "弊社", "当社")


def many_requests(shadow: Shadow, ctx, fmt):
    for s, e, body in _sentences(shadow.text):
        if not REQUEST_END_RE.search(body):
            continue
        tasks = list(TASK_RE.finditer(body))
        if len(tasks) >= 3 or (len(tasks) == 2 and JOIN_RE.search(body) and len(re.findall(r"を|も(?=お|ご)", body)) >= 2):
            yield s, e, "", f"（頼み事が{len(tasks)}つ）"


def thanks_after_apology(shadow: Shadow, ctx, fmt):
    items = list(_sentences(shadow.text))
    main = bool(APOLOGY_SUBJECT_RE.search(shadow.source))
    sorry = [i for i, x in enumerate(items) if APOLOGY_RE.search(x[2])]
    if not sorry:
        return
    for i, (s, e, body) in enumerate(items):
        if i <= sorry[0] or not THANKS_RE.search(body):
            continue
        rest = [x[2] for x in items[i + 1:]]
        last = not any(re.search(r"(?:ます|です|ください|ません|でした)$", r) and not CLOSING_RE.search(r) for r in rest)
        after = (i - 1) in sorry
        presumes = after and re.search(r"ご?(?:理解|了承|容赦|寛容|辛抱|海容)", body)
        near = any(0 < i - k <= 4 and not MINOR_APOLOGY_RE.search(items[k][2]) for k in sorry)
        generic = after and re.search(r"いつも|日頃|平素|ご愛顧|ご利用", body)
        if presumes or generic or (last and (after or main or near) and not SPECIFIC_THANKS_RE.search(body)):
            yield s, e, "", ""


def _line_of(text: str, i: int) -> str:
    s = max(text.rfind(c, 0, i) for c in "。\n") + 1
    e = min((p for c in "。\n" if (p := text.find(c, i)) >= 0), default=len(text))
    return text[s:e]


def open_schedule(shadow: Shadow, ctx, fmt):
    text = shadow.text
    dates = [m for m in DATE_RE.finditer(text) if not DEADLINE_RE.match(text, m.end())]
    offered = [m for m in dates if re.search(r"いかが|候補|可能|都合|空いて|でしょうか|お願い|伺|[時:：]", _line_of(text, m.start()))]
    if len(dates) >= 2 or offered or re.search(r"候補日|候補日時|(?:以下|下記|次)の(?:日程|日時|候補|いずれ|中)|いずれか|(?:来週|再来週|今週)の?(?:前半|後半|中)|\d月中|[上中下]旬|日程調整(?:ページ|URL|リンク)", text):
        return
    for m in ASK_DATE_RE.finditer(text):
        if re.match("ご都合[をは]", m.group()) and DATE_RE.search(text):
            continue  # 決まった日の都合を聞いている
        if m.group().startswith("ご希望") and not re.search(r"打ち?合わせ|面談|訪問|伺|お時間|お目にかか|会議|ミーティング|日程", text):
            continue  # 配達や予約の申し込み
        yield m.start(), m.end(), "", ""


WEEK = "月火水木金土日"
WEEKDAY_RE = re.compile(
    r"(?<![\d/.-])(?:(?P<y>\d{4})[ 　]?[年/.-][ 　]?(?P<m1>\d{1,2})[ 　]?[月/.-][ 　]?(?P<d1>\d{1,2})|(?P<m2>\d{1,2})[ 　]?[月/][ 　]?(?P<d2>\d{1,2}))[ 　]?日?[ 　]?"
    rf"(?:[（(][ 　]?(?P<w1>[{WEEK}])(?:曜日?)?(?:[・･、,/ 　]?[祝休]日?)?[ 　]?[）)]|(?P<w2>[{WEEK}])曜日?)")
UNSURE_DAYS = 120  # 年の無い日付がこれより遠い時は、反対側の年の日付かもしれない


def _today() -> date:
    return date.today()


def _date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def weekday(shadow: Shadow, ctx, fmt):
    """日付に添えた曜日が、暦と合わない所。年が無ければ、今日に一番近い年の日付として見る。"""
    text, today = shadow.text, _today()
    years = {int(y) for y in re.findall(r"(?<!\d)(20\d\d)(?=[ 　]?[年/.-])", shadow.source)}
    for m in WEEKDAY_RE.finditer(text):
        month, day, wrote = int(m["m1"] or m["m2"]), int(m["d1"] or m["d2"]), m["w1"] or m["w2"]
        near = sorted(filter(None, (_date(today.year + i, month, day) for i in (-1, 0, 1))), key=lambda d: abs(d - today))
        if m["y"]:
            maybe = [_date(int(m["y"]), month, day)]
        else:
            line = _line_of(text, m.start())
            told = years | ({today.year - 1} if re.search("昨年|去年|前年", line) else set()) | ({today.year + 1} if re.search("来年|翌年", line) else set())
            far = near and abs(near[0] - today).days > UNSURE_DAYS
            maybe = near[:2 if far else 1] + [_date(y, month, day) for y in told]
        maybe = [d for d in maybe if d]
        if not maybe or any(WEEK[d.weekday()] == wrote for d in maybe):
            continue
        other = next((d.year for d in near if WEEK[d.weekday()] == wrote and d not in maybe), None)
        yield m.start(), m.end(), "", f"（{maybe[0].year}年{month}月{day}日は{WEEK[maybe[0].weekday()]}曜日" + (f"。{wrote}曜日になるのは{other}年）" if other else "）")


CHECKS = {f.__name__: f for f in (foreign_kanji, maybe_foreign_kanji, foreign_script, maybe_foreign_script, markdown_residue, unbalanced_quote, exclamation, emoji,
                                  quote_overuse, mixed_your_company, mixed_our_company, many_requests, thanks_after_apology, open_schedule, weekday)}


def run(name: str, shadow: Shadow, ctx, fmt: str):
    return CHECKS[name](shadow, ctx, fmt)
