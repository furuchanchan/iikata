"""直す力を測る。A＝素の出力、B＝「自然なビジネス日本語に直して」とだけ頼んだ物、C＝この道具と Skill の手順で直した物。

  python3 bench/fix_power.py write    # A を作る
  python3 bench/fix_power.py fix      # B と C を作る
  python3 bench/fix_power.py judge --name claude --command 'claude -p ...'   # 版を伏せて誤りを数えさせる
  python3 bench/fix_power.py report

A を書いたモデルが、B と C でも同じように直す。GPT の素の出力は既にある作り物を使い、直すのは Claude。
--extra を付けると、追加の測り（Qwen が書いた8問を、B も C も Claude が直す）になる。主な測りとは分けて読む。
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "kotobazukai"
sys.path.insert(0, str(SKILL / "scripts"))
from kotobazukai import check, compare  # noqa: E402
from kotobazukai.revise import apply_findings, build_prompt, merge, parse_answer  # noqa: E402

OUT = HERE / "results" / "fix_power"
QWEN = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
CLAUDE = "claude-sonnet-5-6"
CLAUDE_COMMAND = f"claude -p --model {CLAUDE} --effort low --safe-mode --strict-mcp-config --tools '' --no-session-persistence"
PLAIN = "次の文章を、自然なビジネス日本語に直して。直した文章だけを出して。\n\n"
WRITE = "\n\n文面だけを出して。"
BRIEFS = {b["id"]: b for b in json.loads((HERE / "briefs.json").read_text("utf-8"))}

JUDGE = """日本語のビジネス文の審査です。同じ依頼から作った3つの文（{labels}）を読み、それぞれの言葉遣いの誤りを全部挙げてください。どの文がどう作られたかは伏せています。長さや好みでは数えません。

数える誤り：
1 敬語の誤り（二重敬語、尊敬と謙譲の取り違え、自社の人への敬称 など）
2 相手に失礼な言い方（許しを出す、評価する、負担や準備や事情を決めつける、決断を迫る、結果を言い切る）
3 社内の言葉や事情の持ち出し、呼び方の混在（貴社と御社、弊社と当社）
4 お詫びの直後の感謝の結び、1文に3つ以上の頼み事、候補の無い日程の丸投げ
5 直訳調、不自然で意味の通らない日本語、誤字、中国語の字や語
6 場面に合わない記号（Markdown、感嘆符、絵文字）、AI の前置きや後書き、埋めていない空欄
7 依頼に無い事実・日時・理由・約束を足した所、依頼の事実を落としたか変えた所

1か所の誤りは1回だけ数えます。日本の会社員がそのまま送れる言い方は数えません。quote は本文からの抜き出しです（落とした事実の時は、その事実）。

## 依頼
{request}

{texts}

次の形の JSON だけを返してください。誤りが無い文は [] にします。
{{{shape}}}"""


EXTRA = False  # 追加の測りか。True なら、Qwen が書いた文も Claude が直す


def claude(prompt: str, command: str = CLAUDE_COMMAND) -> str:
    with tempfile.TemporaryDirectory() as cwd:
        r = subprocess.run(shlex.split(command), input=prompt, capture_output=True, text=True, cwd=cwd, timeout=600)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout)[-300:])
    return r.stdout.strip()


def ask_all(prompts: dict[str, str]) -> dict[str, str]:
    """問いの番号ごとに、A を書いたモデルへ渡す。手元のモデルは1本ずつ、Claude は並べて動かす。"""
    local = {k: p for k, p in prompts.items() if BRIEFS[k[:2]]["writer"] == "qwen" and not EXTRA}
    remote = {k: p for k, p in prompts.items() if k not in local}
    done = {}
    with ThreadPoolExecutor(12) as pool, tempfile.TemporaryDirectory() as d:
        answers = pool.map(claude, remote.values())
        if local:
            Path(d, "in.json").write_text(json.dumps(local, ensure_ascii=False), "utf-8")
            subprocess.run(["uvx", "--from", "mlx-lm", "python", str(HERE / "local_llm.py"), QWEN, f"{d}/in.json", f"{d}/out.json"], check=True, capture_output=True, timeout=1500)
            done.update(json.loads(Path(d, "out.json").read_text("utf-8")))
        done.update(zip(remote, answers))
    return done


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text("utf-8"))


def save(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")


def cmd_write(_):
    made = ask_all({k: b["request"] + WRITE for k, b in BRIEFS.items() if "text" not in b})
    save("A.json", {k: made.get(k) or b["text"] for k, b in BRIEFS.items()})


def cmd_fix(_):
    a = load("A.json")
    note = lambda k: (SKILL / "references" / f"{BRIEFS[k]['note']}.md").read_text("utf-8")
    prompts = {f"{k}-B": PLAIN + t for k, t in a.items()} | {f"{k}-C": build_prompt(t, note=note(k)) for k, t in a.items()}
    made = ask_all(prompts)
    save("B.json", {k: made[f"{k}-B"] for k in a})
    c, log = {}, {}
    for k, t in a.items():
        try:
            answer = parse_answer(made[f"{k}-C"])
        except ValueError:
            answer = {"findings": []}  # AI の答えが壊れていたら、道具の直しだけを使う
        findings, rejected = merge(t, answer)
        result = apply_findings(t, [f.to_dict() for f in findings])
        c[k] = result["text"]
        log[k] = {"applied": result["applied"], "refused": result["refused"], "rejected": rejected, "left": [f.to_dict() for f in findings if f.replacement is None]}
    save("C.json", c)
    save("C_log.json", log)


def cmd_judge(args):
    versions = {v: load(f"{v}.json") for v in "ABC"}

    def one(k):
        order = random.Random(f"{k}-{args.name}").sample("ABC", 3)  # 並びは問いと審査ごとに変える
        labels = dict(zip("XYZ", order))
        texts = "\n\n".join(f"## 文{x}\n````\n{versions[v][k]}\n````" for x, v in labels.items())
        shape = ", ".join(f'"{x}": [{{"kind": 1, "quote": "…", "why": "短く"}}]' for x in "XYZ")
        prompt = JUDGE.format(labels="・".join(f"文{x}" for x in "XYZ"), request=BRIEFS[k]["request"], texts=texts, shape=shape)
        for attempt in range(3):
            answer = claude(prompt, args.command)
            try:
                data = json.loads(answer[answer.index("{"):answer.rindex("}") + 1], strict=False)
                return k, {v: data[x] for x, v in labels.items()}
            except (ValueError, KeyError):
                continue
        raise RuntimeError(f"{k}: 審査の答えを読めません")

    with ThreadPoolExecutor(args.jobs) as pool:
        save(f"judge_{args.name}.json", dict(pool.map(one, BRIEFS)))


def sign_test(wins: int, losses: int) -> float:
    """両側の符号検定。引き分けは除く。"""
    n = wins + losses
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2 ** n) if n else 1.0


def cmd_report(_):
    judges = {p.stem[6:]: json.loads(p.read_text("utf-8")) for p in sorted(OUT.glob("judge_*.json"))}
    text = {v: load(f"{v}.json") for v in "ABC"}
    mean = {v: {k: sum(len(j[k][v]) for j in judges.values()) / len(judges) for k in BRIEFS} for v in "ABC"}
    rows = {}
    for group, ids in {"全部": list(BRIEFS), **{w: [k for k, b in BRIEFS.items() if b["writer"] == w] for w in ("qwen", "claude", "gpt") if not EXTRA}}.items():
        wins = sum(mean["C"][k] < mean["B"][k] for k in ids)
        losses = sum(mean["C"][k] > mean["B"][k] for k in ids)
        rows[group] = {"n": len(ids), **{v: round(sum(mean[v][k] for k in ids) / len(ids), 2) for v in "ABC"},
                       "by_judge": {n: {v: sum(len(j[k][v]) for k in ids) for v in "ABC"} for n, j in judges.items()},
                       "C<B": wins, "C>B": losses, "p": round(sign_test(wins, losses), 4)}
    broken = {v: {k: p for k in BRIEFS if (p := [x for x in compare(text["A"][k], text[v][k]) if x["level"] == "broken" and x["kind"] not in ("quote", "katakana", "latin")])} for v in "BC"}
    tool = {v: sum(len(check(t)) for t in text[v].values()) for v in "ABC"}
    save("summary.json", {"judged": rows, "broken_values": broken, "tool_count_reference_only": tool,
                          "changed_chars_ratio": {v: round(sum(1 - __import__("difflib").SequenceMatcher(None, text["A"][k], text[v][k], False).ratio() for k in BRIEFS) / len(BRIEFS), 3) for v in "BC"}})
    print((OUT / "summary.json").read_text("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    for name, func in (("write", cmd_write), ("fix", cmd_fix), ("judge", cmd_judge), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.set_defaults(func=func)
        if name == "judge":
            p.add_argument("--name", required=True)
            p.add_argument("--command", required=True, help="指示文を標準入力で受けるコマンド")
            p.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--extra", action="store_true")
    args = parser.parse_args()
    if args.extra:
        main_a = load("A.json")
        EXTRA, OUT = True, HERE / "results" / "fix_power_extra"
        BRIEFS = {k: b for k, b in BRIEFS.items() if b["writer"] == "qwen"}
        save("A.json", {k: main_a[k] for k in BRIEFS})
    args.func(args)
