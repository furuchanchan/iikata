import unittest

from kotobazukai import check
from kotobazukai.hanzi import TO_JA, is_foreign
from kotobazukai.shadow import build_shadow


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
        self.assertEqual(set(), ids("ご拝見しました。 <!-- kotobazukai-ignore-line -->"))
        self.assertEqual([4], [f.line for f in check("kotobazukai-ignore-start\nご拝見しました。\nkotobazukai-ignore-end\nご拝見しました。")])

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


if __name__ == "__main__":
    unittest.main()
