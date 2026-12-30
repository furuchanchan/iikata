"""コマンドの入口。check / prompt / review / apply / compare / gate / rules / mcp"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .engine import AUDIENCES, check, load_rules
from .meaning import compare
from .reply import unanswered
from .revise import apply_findings, ask, build_prompt, merge, parse_answer
from .shadow import FORMATS, detect_format

LABEL = {"error": "誤り", "warn": "注意"}


def _read(path: str) -> str:
    data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def _failed(findings, fail_on: str) -> bool:
    return fail_on != "never" and any(fail_on == "warn" or f.severity == "error" for f in findings)


def _print_text(path: str, findings, broken) -> None:
    name = "標準入力" if path == "-" else path
    for f in findings:
        place = f"{f.question['path']}:{f.question['line']}:{f.question['column']}" if f.question else f"{name}:{f.line}:{f.column}"
        print(f"{place} [{LABEL[f.severity]}] {f.rule} {f.name}「{f.text.replace(chr(10), ' ')}」")
        print(f"    理由：{f.reason}")
        if f.ok_when:
            print(f"    問題ない時：{f.ok_when}")
        if f.suggestion:
            print(f"    直し例：{f.suggestion}")
    for p in broken:
        head = "前後で変わった" if p["level"] == "broken" else "要確認"
        print(f"{name} [{head}] {p['label']}　消えた：{'、'.join(p['lost']) or 'なし'}　増えた：{'、'.join(p['added']) or 'なし'}")


def _github(path: str, f) -> str:
    esc = lambda s: s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    level = "error" if f.severity == "error" else "warning"
    note = f"「{f.text}」{f.reason}" + (f" 直し例：{f.suggestion}" if f.suggestion else "") + (f" 問題ない時：{f.ok_when}" if f.ok_when else "")
    prop = esc(path).replace(",", "%2C").replace(":", "%3A")
    return f"::{level} file={prop},line={f.line},col={f.column},title={f.rule} {f.name}::{esc(note)}"


def cmd_check(args) -> int:
    paths = args.files or ["-"]
    if args.against and len(paths) != 1:
        raise ValueError("--against は1つの文書ずつ使ってください")
    before = _read(args.against) if args.against else None
    files, bad = [], False
    for path in paths:
        text, fmt = _read(path), args.format or detect_format(path)
        findings = check(text, fmt, args.audience, args.protect, args.disable)
        broken = compare(before, text, fmt) if before is not None else []
        bad |= _failed(findings, args.fail_on) or bool(broken)
        files.append((path, findings, broken))
    if args.output == "json":
        print(json.dumps({
            "version": __version__,
            "summary": {s: sum(f.severity == s for _, fs, _ in files for f in fs) for s in ("error", "warn")},
            "files": [{"path": p, "findings": [f.to_dict() for f in fs], **({"changed": br} if before is not None else {})} for p, fs, br in files],
        }, ensure_ascii=False, indent=2))
    elif args.output == "github":
        for path, findings, broken in files:
            for f in findings:
                print(_github(path, f))
    else:
        for path, findings, broken in files:
            _print_text(path, findings, broken)
        counts = [sum(f.severity == s for _, fs, _ in files for f in fs) for s in ("error", "warn")]
        print(f"誤り {counts[0]}件　注意 {counts[1]}件")
    return int(bad)


def _prompt(args, text: str, fmt: str, incoming: str | None) -> str:
    return build_prompt(text, fmt, args.audience, "\n\n".join(_read(p) for p in args.note), incoming)


def cmd_prompt(args) -> int:
    incoming = _read(args.reply_to) if args.reply_to else None
    print(_prompt(args, _read(args.file), args.format or detect_format(args.file), incoming))
    return 0


def _report(path: str, findings, rejected, output: str) -> None:
    if output == "json":
        print(json.dumps({
            "version": __version__,
            "summary": {s: sum(f.severity == s for f in findings) for s in ("error", "warn")},
            "files": [{"path": path, "findings": [f.to_dict() for f in findings], "rejected": rejected}],
        }, ensure_ascii=False, indent=2))
        return
    _print_text(path, findings, [])
    for r in rejected:
        print(f"使わなかった AI の答え：「{r.get('text')}」　理由：{r['why']}")
    print(f"誤り {sum(f.severity == 'error' for f in findings)}件　注意 {sum(f.severity == 'warn' for f in findings)}件")


def cmd_review(args) -> int:
    text, fmt = _read(args.file), args.format or detect_format(args.file)
    if bool(args.ai) == bool(args.answer):
        raise ValueError("--ai か --answer のどちらか1つを付けてください")
    incoming = _read(args.reply_to) if args.reply_to else None
    answer = parse_answer(_read(args.answer) if args.answer else ask(args.ai, _prompt(args, text, fmt, incoming)))
    findings, rejected = merge(text, answer, fmt, args.audience)
    if incoming is not None:
        missed, unsure = unanswered(text, incoming, args.reply_to, answer)
        findings, rejected = findings + missed, rejected + unsure
    _report(args.file, findings, rejected, args.output)
    return int(_failed(findings, args.fail_on))


def cmd_apply(args) -> int:
    source, fmt = _read(args.file), args.format or detect_format(args.file)
    data = json.loads(_read(args.findings), strict=False)
    result = apply_findings(source, data["files"][0]["findings"], fmt, args.audience)
    if args.write and result["text"] != source:
        Path(args.file).write_bytes(result["text"].encode("utf-8"))
    if args.output == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.output == "body":
        sys.stdout.buffer.write(result["text"].encode("utf-8"))
    else:
        for e in result["applied"]:
            print(f"直した：「{e['text']}」→「{e['replace']}」")
        for e in result["refused"]:
            print(f"当てない：「{e['text']}」→「{e['replace']}」　理由：{e['why']}")
        print(f"直した {len(result['applied'])}件　当てない {len(result['refused'])}件" + ("" if args.write else "　（--write を付けると書き込みます）"))
    return int(bool(result["refused"]))


# 送る文の種類。知らない値は、本文から決める
KINDS = {"mail": {"audience": "external", "mail": True}, "form": {"audience": "external", "mail": True}, "dm": {"audience": "external", "mail": False}}


def gate(request: dict) -> dict:
    """送信前の点検につなぐ形。{"text", "kind"} を受けて、止める物（stops）と知らせる物（notes）に分ける。"""
    result: dict[str, list] = {"stops": [], "notes": []}
    kind = request.get("kind")
    for f in check(request["text"], **(KINDS.get(kind, {}) if isinstance(kind, str) else {})):
        why = f.reason + (f"直し方：{f.suggestion}" if f.suggestion else "") + (f" 問題ない時：{f.ok_when}" if f.ok_when else "")
        result["stops" if f.severity == "error" else "notes"].append({"rule": f"{f.rule} {f.name}", "text": f.text, "why": why})
    return result


def cmd_gate(args) -> int:
    result = gate(json.loads(_read("-"), strict=False))
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(result["stops"]))


def cmd_compare(args) -> int:
    problems = compare(_read(args.before), _read(args.after), args.format or detect_format(args.after))
    if args.output == "json":
        print(json.dumps(problems, ensure_ascii=False, indent=2))
    else:
        _print_text(args.after, [], problems)
        print(f"前後で変わった所 {len(problems)}件")
    return int(bool(problems))


def cmd_rules(args) -> int:
    rules = sorted(load_rules(), key=lambda r: r.id)
    if args.output == "json":
        keys = ("id", "name", "severity", "reason", "ok_when", "suggestion", "context", "bad", "good")
        print(json.dumps([{k: getattr(r, k) for k in keys} for r in rules], ensure_ascii=False, indent=2))
    else:
        for r in rules:
            print(f"{r.id} [{LABEL[r.severity]}] {r.name}" + ("（社外に出す文だけ）" if r.context else ""))
    return 0


def cmd_mcp(args) -> int:
    from .mcp import serve

    return serve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iikata", description="日本語のビジネス文の、言葉遣いの誤りとモデルの日本語の崩れを見つけます。",
                                     epilog="終了コード：0＝指摘なし、1＝指摘あり、2＝道具の失敗")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    def output(p, *choices):
        p.add_argument("--output", choices=["text", "json", *choices], default="text")
        p.add_argument("--json", dest="output", action="store_const", const="json", help="--output json と同じ")

    p = sub.add_parser("check", help="検査する")
    p.add_argument("files", nargs="*", help="省略するか - で標準入力")
    p.add_argument("--format", choices=FORMATS, help="省略すると拡張子で決める。標準入力は text")
    p.add_argument("--audience", choices=AUDIENCES, default="auto", help="読み手。auto は本文の「貴社」「お世話になっております」などから決める")
    p.add_argument("--fail-on", choices=["warn", "error", "never"], default="warn", help="この強さ以上の指摘があれば終了コード1（既定 warn）")
    p.add_argument("--against", metavar="FILE", help="直す前の文書。数字・日時・固有名詞・否定の変化も調べる")
    p.add_argument("--protect", action="append", default=[], metavar="WORD", help="触らない語。複数可")
    p.add_argument("--disable", action="append", default=[], metavar="ID", help="使わないルールの番号。複数可")
    output(p, "github")
    p.set_defaults(func=cmd_check)

    def common(p):
        p.add_argument("--format", choices=FORMATS)
        p.add_argument("--audience", choices=AUDIENCES, default="auto")

    p = sub.add_parser("prompt", help="文脈で決まる誤りを AI に読ませる指示文を作る。どの言語モデルにも渡せる")
    p.add_argument("file", help="- で標準入力")
    common(p)
    p.add_argument("--note", action="append", default=[], metavar="FILE", help="場面の注意を書いたファイル。複数可")
    p.add_argument("--reply-to", metavar="FILE", help="相手のメール。渡すと、返信が答えていない質問・頼み事も挙げる")
    p.set_defaults(func=cmd_prompt)

    p = sub.add_parser("review", help="道具の指摘と AI の指摘を、1件ずつ確かめて1つの一覧にする")
    p.add_argument("file", help="- で標準入力")
    common(p)
    p.add_argument("--ai", metavar="COMMAND", help="指示文を標準入力で受け、答えを標準出力に出すコマンド。例：'claude -p --safe-mode'")
    p.add_argument("--answer", metavar="FILE", help="prompt の指示文に対する AI の答え。- で標準入力")
    p.add_argument("--note", action="append", default=[], metavar="FILE", help="場面の注意を書いたファイル（--ai と一緒に使う）")
    p.add_argument("--reply-to", metavar="FILE", help="相手のメール。渡すと、返信が答えていない質問・頼み事も挙げる")
    p.add_argument("--fail-on", choices=["warn", "error", "never"], default="warn")
    output(p)
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("apply", help="指摘の一覧の直しを、1件ずつ確かめて当てる")
    p.add_argument("file")
    common(p)
    p.add_argument("--findings", required=True, metavar="FILE", help="review か check の --json の出力。- で標準入力")
    p.add_argument("--write", action="store_true", help="ファイルを書き換える")
    output(p, "body")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("gate", help="送信前の点検につなぐ形。標準入力の JSON（text と kind）を、止める物と知らせる物に分けて返す")
    p.set_defaults(func=cmd_gate)

    p = sub.add_parser("compare", help="直す前と後で、数字・日時・固有名詞・否定が変わっていないかを調べる")
    p.add_argument("before")
    p.add_argument("after", help="- で標準入力")
    p.add_argument("--format", choices=FORMATS)
    output(p)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("rules", help="ルールの一覧")
    output(p)
    p.set_defaults(func=cmd_rules)

    p = sub.add_parser("mcp", help="MCP サーバーとして標準入出力で動かす")
    p.set_defaults(func=cmd_mcp)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BrokenPipeError:
        return 2
    except Exception as error:  # 終了コード1（指摘あり）と取り違えられないように、失敗は必ず2で返す
        print(f"iikata: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
