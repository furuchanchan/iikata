import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

from iikata.reply import unanswered
from iikata.revise import apply_findings, build_prompt, parse_answer

from .test_cli import run
from .test_revise import TEXT, ai

MAIL = """お世話になっております。ヒノデ文具の倉田です。
ご希望の納期と
部数をお知らせください。見本は送っていただけますか。

> 色は何色がよろしいですか。
-----Original Message-----
箱は必要ですか。
"""
REPLY = "お世話になっております。\n納期は12月10日を希望します。\n> 見本は送っていただけますか。\n"


def q(ask, state="漏れ", reply=None, part=None):
    return {"ask": ask, "part": part, "reply": reply, "state": state}


def look(*questions, mail=MAIL):
    return unanswered(REPLY, mail, "mail.txt", {"questions": list(questions)})


class Unanswered(unittest.TestCase):
    def test_a_missing_answer_is_a_warning_with_the_place_in_the_mail(self):
        (f,), rejected = look(q("見本は送っていただけますか。"))
        s = MAIL.index("見本は")
        self.assertEqual(("Q1", "warn", "ai", None, "", []), (f.rule, f.severity, f.source, f.replacement, f.suggestion, rejected))
        self.assertEqual({"path": "mail.txt", "text": "見本は送っていただけますか。", "start": s, "end": s + 14, "line": 3, "column": 13}, f.to_dict()["question"])
        self.assertIn("「見本は送っていただけますか。」の答えが", f.reason)

    def test_one_part_of_a_sentence_across_lines(self):
        ask = "ご希望の納期と部数をお知らせください。"
        findings, rejected = look(q(ask, "答えた", "納期は12月10日", "納期"), q(ask, part="部数"), q(ask, part="部数"))
        self.assertEqual((["部数"], []), ([f.text for f in findings], rejected))
        self.assertEqual((3, 1), (findings[0].question["line"], findings[0].question["column"]))

    def test_what_cannot_be_confirmed_is_not_a_finding(self):
        for x in (q("色は何色がよろしいですか。"), q("箱は必要ですか。"), q("無い質問ですか。"), q(None), q("見本は送っていただけますか。", part="色"),
                  q("見本は送っていただけますか。", "答えた", "見本は明日送ります"), q("見本は送っていただけますか。", "答えた", "見本は送っていただけますか。"),
                  q("見本は送っていただけますか。", "後で答える"), q("見本は送っていただけますか。", "不明"), q("見本は送っていただけますか。", reply="納期は12月10日")):
            with self.subTest(x=x):
                findings, rejected = look(x)
                self.assertEqual(([], 1), (findings, len(rejected)))
                self.assertTrue(rejected[0]["why"])

    def test_answered_or_no_answer_needed(self):
        self.assertEqual(([], []), look(q("見本は送っていただけますか。", "返事は不要"), q("見本は送っていただけますか。", "断った", "12月10日を\n希望します")))

    def test_outlook_history_is_not_a_new_question(self):
        mail = "見本はありますか。\n\n差出人: 三谷\n送信日時: 2026年10月1日\n件名: 見本\n\n色は何色ですか。\n"
        findings, _ = look(q("見本はありますか。"), q("色は何色ですか。"), mail=mail)
        self.assertEqual(["見本はありますか。"], [f.text for f in findings])

    def test_an_answer_without_questions_is_a_failure(self):
        with self.assertRaises(ValueError):
            unanswered(REPLY, MAIL, "mail.txt", parse_answer('{"findings": []}'))


class Prompt(unittest.TestCase):
    def test_the_mail_is_added_to_the_same_prompt(self):
        p = build_prompt(REPLY, incoming=MAIL + "`````\n")
        for part in ("## 答え漏れ", MAIL.strip(), REPLY.strip(), '"questions"', '"findings"', "\n``````\n"):
            self.assertIn(part, p)

    def test_without_the_mail_nothing_changes(self):
        # --reply-to を足す前の指示文と出力の控え。型やルールを直した時だけ、作り直す
        sha = lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]
        self.assertEqual("4b052d549caf062f", sha(run("prompt", "-", stdin=TEXT)[1]))
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.json").write_text(json.dumps({"findings": [ai("たいした手間ではないので", "恐れ入りますが"), ai("無い字", None)]}), "utf-8")
            args = ("review", "-", "--answer", str(Path(d, "a.json")))
            self.assertEqual("f3410c3a6bd37375", sha(run(*args, stdin=TEXT)[1]))
            data = json.loads(run(*args, "--json", stdin=TEXT)[1])
            self.assertEqual("1d4e674b8c814b97", sha(json.dumps(data["files"], ensure_ascii=False)))


class CommandLine(unittest.TestCase):
    def test_review_then_apply(self):
        with tempfile.TemporaryDirectory() as d:
            mail, doc, fake, answer, out = (str(Path(d, n)) for n in ("mail.txt", "a.txt", "ai.py", "answer.json", "f.json"))
            Path(mail).write_text(MAIL, "utf-8")
            Path(doc).write_text(REPLY, "utf-8")
            Path(answer).write_text(json.dumps({"questions": [q("見本は送っていただけますか。")], "findings": []}), "utf-8")
            Path(fake).write_text(f"import sys\nassert '## 相手のメール' in sys.stdin.read()\nprint(open({answer!r}).read())\n", "utf-8")
            self.assertIn("## 相手のメール", run("prompt", doc, "--reply-to", mail)[1])
            by_ai = run("review", doc, "--reply-to", mail, "--ai", f"'{sys.executable}' '{fake}'", "--json")
            self.assertEqual(by_ai, run("review", doc, "--reply-to", mail, "--answer", answer, "--json"))
            data = json.loads(by_ai[1])
            self.assertEqual((1, {"error": 0, "warn": 1}, mail), (by_ai[0], data["summary"], data["files"][0]["findings"][0]["question"]["path"]))
            self.assertIn(f"{mail}:3:13 [注意] Q1 答え漏れ「見本は送っていただけますか。」", run("review", doc, "--reply-to", mail, "--answer", answer)[1])
            Path(out).write_text(by_ai[1], "utf-8")
            self.assertEqual(0, run("apply", doc, "--findings", out, "--write")[0])
            self.assertEqual(REPLY, Path(doc).read_text("utf-8"))
            # 直しを手で書き足しても、当てない
            self.assertEqual(REPLY, apply_findings(REPLY, [{**data["files"][0]["findings"][0], "replacement": "見本を送ります。"}])["text"])


if __name__ == "__main__":
    unittest.main()
