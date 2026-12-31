import unittest
from datetime import date, timedelta
from unittest import mock

from iikata import check
from iikata.hanzi import TO_JA, is_foreign
from iikata.shadow import build_shadow


def ids(text, **kw):
    return {f.rule for f in check(text, **kw)}


class Protected(unittest.TestCase):
    def test_quotes_urls_code_and_replies_are_not_checked(self):
        for text in ("「ご拝見しました」とありました。", "https://example.com/资料 をご覧ください。", "`资料` の列です。",
                     "> 弊社が資料をご覧になりました。\n承知しました。", "承知しました。\n-----Original Message-----\n资料をお送りします。",
                     "{{資料をご拝見}}の欄です。", "资料.xlsx をお送りします。"):
            with self.subTest(text=text):
                self.assertEqual(set(), ids(text) - {"A101"})

    def test_ignore_marks(self):
        self.assertEqual(set(), ids("ご拝見しました。 <!-- iikata-ignore-line -->"))
        self.assertEqual([4], [f.line for f in check("iikata-ignore-start\nご拝見しました。\niikata-ignore-end\nご拝見しました。")])

    def test_shadow_keeps_length_and_lines(self):
        text = "# 見出し\n「引用」と `code`\n| a | b |\n> 返信\n"
        for fmt in ("text", "markdown", "html"):
            s = build_shadow(text, fmt)
            self.assertEqual(len(text), len(s.text))
            self.assertEqual(len(text), len(s.marks))
            self.assertTrue(all(s.text[i] == "\n" for i, c in enumerate(text) if c == "\n"))

    def test_protected_words_and_disabled_rules(self):
        self.assertEqual(set(), ids("资料館へ伺います。", protect=["资料館"]))
        self.assertEqual(set(), ids("ご拝見しました。", disable=["B005"]))


class ForeignKanji(unittest.TestCase):
    def test_japanese_variants_and_names_are_kept(self):
        for text in ("髙橋様、﨑山様、濵田様、渡邉様、齋藤様、德永様、惠子様", "國學院、慶應義塾、醫學", "比亚迪の車", "深圳市华星电子有限公司の王偉様",
                     "陈 小明様", "担当：张伟", "刘洋と申します。", "ご査収ください。鯖江市・鰺ヶ沢町・彅", "葛󠄀城市"):
            with self.subTest(text=text):
                self.assertFalse({"A001", "A105"} & ids(text))

    def test_simplified_is_found_with_place_and_suggestion(self):
        f = check("お世話になっております。\n会议の时间を変更します。")[0]
        self.assertEqual(("A105", "warn", 2, 1, "会议", "日本語の語なら「会議」"), (f.rule, f.severity, f.line, f.column, f.text, f.suggestion))
        for text in ("顾客のご意见", "许可を得ました。", "関連する项目", "您のご意見", "今后の予定", "请ご確認ください。"):
            with self.subTest(text=text):
                self.assertIn("A105", ids(text))

    def test_only_a_word_inside_a_polite_form_is_an_error(self):
        for text in ("ご确认ください。", "明日ご连絡いたします。", "お电话いただけますか。", "ご确认をお願いします。ご查收ください。", "お问い合わせください。", "ご览になりました。",
                     "お世話になっております。\n资料をお送りしますので、ご确认ください。"):
            with self.subTest(text=text):
                self.assertIn("A001", ids(text))
        for text in ("确认してください。", "ご确认のほど、お願いします。", "りんご苹果ください。", "なお华星いたします。", "ご担当刘样ください。",
                     # 中国語の文や、字の話が載っている文書では、敬語の形でも断定しない
                     "先方の返信は次のとおりです。\n已收到资料。\nご确认ください。", "ご确认ください。谢谢！", "時间表と会议时间です。ご确认ください。",
                     "看板の文言は、ご确认ください、でした。", "誤：ご确认ください\n正：ご確認ください", "ご确认ください → ご確認ください", "「请确认」と書かれていました。ご确认ください。"):
            with self.subTest(text=text):
                self.assertNotIn("A001", ids(text))

    def test_suggestion_table_points_to_japanese_characters(self):
        for a, b in TO_JA.items():
            self.assertFalse(is_foreign(b), (a, b))


class Audience(unittest.TestCase):
    def test_internal_text_skips_rules_for_clients(self):
        text = "お疲れさまです。\n明日のMTGはリスケします。"
        self.assertNotIn("C105", ids(text))
        self.assertIn("C105", ids(text, audience="external"))

    def test_markdown_file_may_have_marks(self):
        self.assertNotIn("A101", ids("## 概要\n**重要**です。", fmt="markdown"))
        self.assertIn("A101", ids("## 概要\n**重要**です。"))

    def test_date_candidates_stop_the_schedule_rule(self):
        ask = "お打ち合わせの件で、ご都合のよい日時をお知らせください。"
        self.assertIn("C108", ids(ask))
        self.assertNotIn("C108", ids("1月12日（火）14時、1月13日（水）10時が空いております。" + ask))

    def test_one_place_gets_one_finding(self):
        fs = check("資料はご拝見されましたか。")
        self.assertEqual(1, len(fs), fs)


class Weekday(unittest.TestCase):
    def found(self, text, today=date(2026, 12, 20)):
        with mock.patch("iikata.checks._today", return_value=today):
            return [f.reason for f in check(text) if f.rule == "A115"]

    def test_right_dates_have_no_finding(self):
        # どの日に点検しても、前後半年の正しい日付には、どの書き方でも指摘しない
        forms = ("{m}月{d}日（{w}）", "{m}/{d}({w})", "{m}月{d}日 {w}曜日", "{m:02}/{d:02}（{w}曜）", "{y}年{m}月{d}日（{w}・祝）", "{y}/{m}/{d}({w})", "{y}-{m:02}-{d:02} ({w})")
        for today in (date(2026, 12, 20), date(2027, 1, 5), date(2028, 2, 29), date(2027, 7, 1)):
            for i in range(-182, 183):
                day = today + timedelta(i)
                text = "、".join(f.format(y=day.year, m=day.month, d=day.day, w="月火水木金土日"[day.weekday()]) for f in forms)
                self.assertEqual([], self.found(text, today), (today, text))

    def test_wrong_weekday_is_found_even_if_it_fits_the_year_before(self):
        self.assertIn("（2027年1月5日は火曜日。月曜日になるのは2026年）", self.found("1月5日（月）に伺います。")[0])
        self.assertIn("（2026年12月22日は火曜日）", self.found("12/22（金）に伺います。")[0])
        for text in ("１月５日（月）", "1/5 (月)", "1月5日月曜日", "2027年1月5日（月）", "1月11日（火・祝）", "1月5日（月曜日）"):
            with self.subTest(text=text):
                self.assertEqual(1, len(self.found(text)))

    def test_another_year_is_not_a_mistake(self):
        for text in ("2025年12月1日（月）に始めました。", "2025年の実績です。\n12月1日（月）に始めました。", "昨年の12月1日（月）に始めました。", "来年の12月1日（水）に開きます。",
                     "7/2（木）", "7/2（金）", "「1月5日（月）」とありました。", "> 1月5日（月）に伺います。", "1/2（半分）", "13/5（月）", "2/30（月）", "1月9日・10日（土日）", "26/1/5（月）"):
            with self.subTest(text=text):
                self.assertEqual([], self.found(text))


if __name__ == "__main__":
    unittest.main()
