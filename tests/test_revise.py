import json
import sys
import tempfile
import unittest
from pathlib import Path

from kotobazukai.meaning import negation_flipped
from kotobazukai.revise import apply_findings, build_prompt, merge, parse_answer, reading_types

from .test_cli import run

TEXT = "お世話になっております。\n弊社が資料をご覧になりました。費用は3万円です。\nたいした手間ではないので、ご返送ください。\nよろしくお願いいたします。\n"


def ai(text, replace, rule="R3"):
    return {"rule": rule, "text": text, "reason": "理由", "replace": replace}


class Merge(unittest.TestCase):
    def test_ai_finding_has_the_same_shape_as_the_tool(self):
        findings, rejected = merge(TEXT, {"findings": [ai("たいした手間ではないので", "恐れ入りますが")]})
        self.assertEqual([("B001", "error", "tool"), ("R3", "warn", "ai")], [(f.rule, f.severity, f.source) for f in findings])
        self.assertEqual((3, 1, "恐れ入りますが", []), (findings[1].line, findings[1].column, findings[1].replacement, rejected))

    def test_text_must_be_in_the_document(self):
        for x in (ai("無い字", None), ai("", None), ai("3万円", None, "X9"), {"rule": "R3"}, "x"):
            findings, _ = merge(TEXT, {"findings": [x]})
            self.assertEqual(["B001"], [f.rule for f in findings])

    def test_a_replacement_that_breaks_values_is_dropped_but_the_finding_stays(self):
        for old, new in (("費用は3万円です。", "費用は5万円です。"), ("費用は3万円です。", ""), ("よろしくお願いいたします。", "10月5日によろしくお願いいたします。"),
                         ("よろしくお願いいたします。", "株式会社ミナト精工までお願いいたします。"), ("よろしくお願いいたします。", "ご拝見ください。"),
                         ("よろしくお願いいたします。", "必要な書類もあわせてお送りします。ご不明な点は担当までお問い合わせください。よろしくお願いいたします。")):
            with self.subTest(old=old, new=new):
                findings, rejected = merge(TEXT, {"findings": [ai(old, new)]})
                self.assertEqual([None], [f.replacement for f in findings if f.source == "ai"])
                self.assertTrue(rejected[0]["why"])

    def test_ai_can_dismiss_a_warning_but_not_an_error(self):
        text = "弊社が資料をご覧になりました。資料はご自由にお使いください。"
        findings, _ = merge(text, {"findings": [], "tool": [{"n": 1, "ok": True}, {"n": 2, "ok": True}]})
        self.assertEqual(["B001"], [f.rule for f in findings])

    def test_overlap_keeps_one_finding_with_the_tool_rule(self):
        findings, _ = merge(TEXT, {"findings": [ai("弊社が資料をご覧になりました。", "弊社が資料を拝見しました。", "R1")]})
        self.assertEqual([("B001", "error", "弊社が資料を拝見しました。")], [(f.rule, f.severity, f.replacement) for f in findings])

    def test_flipped_negation(self):
        for a, b in (("お受けできません", "お受けできます"), ("値引きはできません", "値引きは可能です"), ("必要です", "必要ありません")):
            self.assertTrue(negation_flipped(a, b), (a, b))
        for a, b in (("たいした手間ではないので", "お手数をおかけしますが"), ("事前の準備は不要です。", ""), ("お送りいただけないでしょうか", "お送りいただけますか")):
            self.assertFalse(negation_flipped(a, b), (a, b))


class Apply(unittest.TestCase):
    def fixed(self, *items):
        findings, _ = merge(TEXT, {"findings": list(items)})
        return apply_findings(TEXT, [f.to_dict() for f in findings])

    def test_only_the_listed_places_change(self):
        r = self.fixed(ai("弊社が資料をご覧になりました。", "弊社が資料を拝見しました。", "R1"), ai("たいした手間ではないので、", "恐れ入りますが、"))
        self.assertEqual(TEXT.replace("ご覧になりました", "拝見しました").replace("たいした手間ではないので", "恐れ入りますが"), r["text"])
        self.assertEqual((2, 0), (len(r["applied"]), len(r["refused"])))

    def test_removing_a_whole_line_leaves_no_gap(self):
        r = self.fixed(ai("たいした手間ではないので、ご返送ください。", ""))
        self.assertEqual(TEXT.replace("たいした手間ではないので、ご返送ください。\n", ""), r["text"])

    def test_stale_or_broken_findings_are_refused(self):
        f = {"rule": "R3", "start": 0, "end": 3, "text": "別の字", "replacement": "x"}
        self.assertEqual((TEXT, 1), (lambda r: (r["text"], len(r["refused"])))(apply_findings(TEXT, [f])))
        i = TEXT.index("3万円")
        f = {"rule": "R3", "start": i, "end": i + 3, "text": "3万円", "replacement": "5万円"}
        self.assertEqual((TEXT, 1), (lambda r: (r["text"], len(r["refused"])))(apply_findings(TEXT, [f])))


class ForeignNames(unittest.TestCase):
    TEXT = "展示会の资料館で、华东の担当と会います。\n附件をご確認ください。担当の김様です。\n"

    def test_apply_never_changes_letters_that_may_be_a_name(self):
        findings, _ = merge(self.TEXT, {"findings": []})
        self.assertEqual({"A105", "A106"}, {f.rule for f in findings})
        self.assertEqual({None}, {f.replacement for f in findings})
        # AI が直しを書いても、当てない
        notes = [{"n": i, "replace": "資料館"} for i in range(1, len(findings) + 1)]
        findings, rejected = merge(self.TEXT, {"findings": [ai("展示会の资料館で、", "展示会の資料館で、", "R9"), ai("附件をご確認ください。", "資料をご確認ください。", "R9")], "tool": notes})
        self.assertTrue(rejected)
        self.assertEqual(self.TEXT, apply_findings(self.TEXT, [f.to_dict() for f in findings])["text"])
        i = self.TEXT.index("资料")
        raw = {"rule": "A105", "start": i, "end": i + 2, "text": "资料", "replacement": "資料"}
        self.assertEqual(self.TEXT, apply_findings(self.TEXT, [raw])["text"])

    def test_a_certain_one_is_fixed(self):
        text = "资料をお送りします。ご确认ください。"
        findings, _ = merge(text, {"findings": []})
        self.assertEqual("资料をお送りします。ご確認ください。", apply_findings(text, [f.to_dict() for f in findings])["text"])


class Prompt(unittest.TestCase):
    def test_prompt_has_types_findings_and_text(self):
        p = build_prompt(TEXT, note="短く書く")
        for part in ("[誤り] 2行目", TEXT.strip(), "短く書く", *reading_types()):
            self.assertIn(part, p)
        self.assertIn("`````", build_prompt("````\nx\n````"))

    def test_every_type_is_complete(self):
        self.assertEqual(10, len(reading_types()))
        for t in reading_types().values():
            self.assertTrue(all(t[k] for k in ("name", "wrong", "ok", "bad", "good")))
            self.assertEqual([], merge(t["good"], {"findings": []})[0], t["id"])  # 良い例に、道具の指摘が出ない

    def test_parse_answer_with_talk_around_it(self):
        body = {"findings": [ai("a", "b")]}
        self.assertEqual(body, parse_answer("はい。\n```json\n" + json.dumps(body) + "\n```\n以上です。"))
        self.assertEqual(body, parse_answer(json.dumps(body["findings"])))
        self.assertEqual([], parse_answer('{"findings": []}')["findings"])
        with self.assertRaises(ValueError):
            parse_answer("当たる所はありません。")


class CommandLine(unittest.TestCase):
    def test_review_then_apply(self):
        with tempfile.TemporaryDirectory() as d:
            doc, fake, out = Path(d, "a.txt"), Path(d, "ai.py"), Path(d, "f.json")
            doc.write_text(TEXT, "utf-8")
            answer = json.dumps({"findings": [ai("たいした手間ではないので", "恐れ入りますが")]})
            fake.write_text(f"import sys\nassert '## 本文' in sys.stdin.read()\nprint({answer!r})\n", "utf-8")
            code, text, _ = run("review", str(doc), "--ai", f"'{sys.executable}' '{fake}'", "--json")
            self.assertEqual((1, {"error": 1, "warn": 1}), (code, json.loads(text)["summary"]))
            out.write_text(text, "utf-8")
            self.assertEqual(0, run("apply", str(doc), "--findings", str(out), "--write")[0])
            self.assertIn("恐れ入りますが、ご返送ください。", doc.read_text("utf-8"))
            self.assertEqual(1, run("review", str(doc), "--answer", "-", stdin=answer)[0])
            fake.write_text("raise SystemExit(3)", "utf-8")
            self.assertEqual(2, run("review", str(doc), "--ai", f"'{sys.executable}' '{fake}'")[0])
            self.assertEqual(2, run("review", str(doc))[0])


class ValuesAtTheSpot(unittest.TestCase):
    TEXT = "10月5日に3名で伺います。\n3件のお願いがあり、来週火曜にお電話いたしますので、必ずご対応ください。\n10月5日の件、お一人でご準備いただく必要はありません。\n"

    def replacement(self, old, new):
        findings, rejected = merge(self.TEXT, {"findings": [ai(old, new)]})
        found = [f for f in findings if f.source == "ai"]
        self.assertEqual(1, len(found))
        return found[0].replacement, rejected

    def test_a_number_or_date_that_is_also_elsewhere_must_not_vanish(self):
        for old, new in (("10月5日の件、", ""), ("10月5日に3名で伺います。", "10月5日に伺います。"), ("来週火曜にお電話いたしますので、必ずご対応ください。", "お電話いたします。"),
                         ("3件のお願いがあり、", "お願いがあり、"), ("必ずご対応ください", "次の3点をご対応ください")):
            with self.subTest(old=old, new=new):
                kept, rejected = self.replacement(old, new)
                self.assertIsNone(kept)
                self.assertIn("数字・日時が変わる", rejected[0]["why"])

    def test_the_same_value_written_another_way_is_kept(self):
        for old, new in (("3名で伺います", "3人で参ります"), ("必ずご対応ください", "ご対応いただけますと幸いです")):
            self.assertEqual(new, self.replacement(old, new)[0])


if __name__ == "__main__":
    unittest.main()
