import unittest

from iikata import compare


def kinds(before, after):
    return {p["kind"]: p["level"] for p in compare(before, after)}


class Compare(unittest.TestCase):
    def test_same_value_in_another_form_is_fine(self):
        for a, b in (("10月5日の14時", "10/5の14:00"), ("午後3時", "15時"), ("５部", "5部"), ("1,200円", "1200円"), ("10時半", "10:30"), ("2027年1月5日", "2027/1/5")):
            with self.subTest(a=a):
                self.assertEqual({}, kinds(a, b))

    def test_broken_values_are_found(self):
        self.assertEqual({"number": "broken"}, kinds("10月5日の14時", "10月6日の14時"))
        self.assertEqual({"number": "broken"}, kinds("費用は3万円です。", "費用は安価です。"))
        self.assertEqual({"number": "broken"}, kinds("伺います。", "15日に伺います。"))
        self.assertEqual({"person": "broken"}, kinds("田中様へ送ります。", "山田様へ送ります。"))
        self.assertIn("company", kinds("株式会社ミナト精工の件です。", "先方の件です。"))
        self.assertIn("url", kinds("https://example.com/a をご覧ください。", "https://example.com/b をご覧ください。"))

    def test_reversed_negation_asks_for_confirmation(self):
        self.assertEqual({"negation": "confirm"}, kinds("値引きはできません。", "値引きはできます。"))
        self.assertEqual({}, kinds("お送りいただけないでしょうか。", "お送りいただけますでしょうか。"))

    def test_removing_a_flagged_part_is_not_a_break(self):
        self.assertEqual({}, kinds("お世話になっております。事前のご準備は不要です。10時に伺います。", "お世話になっております。10時に伺います。"))
        self.assertEqual({}, kinds("弊社の資料はASAPでお送りします。貴社に伺います。", "弊社の資料はできるだけ早くお送りします。貴社に伺います。"))

    def test_a_lost_unit_or_day_asks_for_confirmation(self):
        self.assertEqual({"number": "confirm"}, kinds("3名で伺います。資料は3件です。", "伺います。資料は3件です。"))
        self.assertEqual({"number": "confirm"}, kinds("来週火曜に伺います。", "伺います。"))
        self.assertEqual({}, kinds("本日中に、水曜日まで、2名で", "今日中に、水曜まで、2人で"))


if __name__ == "__main__":
    unittest.main()
