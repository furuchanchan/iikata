"""辞書の例文そのものが試験になる。ルールを足す時は、当たる例と当ててはいけない例を必ず書く。"""
import re
import unittest

from kotobazukai import check, load_rules
from kotobazukai.checks import CHECKS

RULES = load_rules()


class RuleExamples(unittest.TestCase):
    def test_bad_examples_are_found(self):
        for rule in RULES:
            for text in rule.bad:
                with self.subTest(rule=rule.id, text=text):
                    self.assertIn(rule.id, {f.rule for f in check(text)})

    def test_good_examples_have_no_finding_at_all(self):
        for rule in RULES:
            for text in rule.good:
                with self.subTest(rule=rule.id, text=text):
                    self.assertEqual([], [(f.rule, f.text) for f in check(text)])

    def test_every_rule_is_complete(self):
        self.assertEqual(len(RULES), len({r.id for r in RULES}))
        for r in RULES:
            with self.subTest(rule=r.id):
                self.assertRegex(r.id, r"^[ABC]\d{3}$")
                self.assertIn(r.severity, ("error", "warn"))
                self.assertTrue(r.reason and r.bad and r.good)
                self.assertTrue(bool(r.patterns) != bool(r.check))
                self.assertIn(r.context, ("", "external", "letter", "mail"))
                if r.check:
                    self.assertIn(r.check, CHECKS)
                if r.severity == "warn":  # 場面しだいの物は、問題ない時を必ず書く
                    self.assertTrue(r.ok_when)

    def test_suggestion_from_a_pattern_is_itself_clean(self):
        for rule in RULES:
            for text in rule.bad:
                for f in check(text):
                    m = re.fullmatch(r"「(.+)」", f.suggestion)
                    if f.rule == rule.id and m and rule.severity == "error":
                        fixed = text[:f.start] + m.group(1) + text[f.end:]
                        with self.subTest(rule=rule.id, fixed=fixed):
                            self.assertNotIn(rule.id, {g.rule for g in check(fixed)})


if __name__ == "__main__":
    unittest.main()
