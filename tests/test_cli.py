import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUN = Path(__file__).resolve().parent.parent / "skills" / "iikata" / "scripts" / "run.py"
CLEAN = "お世話になっております。\n資料をお送りします。ご査収ください。\n"
ERROR = "お世話になっております。\n弊社が資料をご覧になりました。\n"
WARN = "お世話になっております。\n資料はご自由にお使いください。\n"


def run(*args, stdin=""):
    r = subprocess.run([sys.executable, str(RUN), *args], input=stdin.encode(), capture_output=True, timeout=30)
    return r.returncode, r.stdout.decode(), r.stderr.decode()


class Check(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(0, run("check", stdin=CLEAN)[0])
        self.assertEqual(1, run("check", stdin=ERROR)[0])
        self.assertEqual(1, run("check", stdin=WARN)[0])
        self.assertEqual(2, run("check", "/no/such/file")[0])
        self.assertEqual(2, run("check", "--no-such-option")[0])

    def test_fail_on_error_ignores_warnings(self):
        self.assertEqual(0, run("check", "--json", "--fail-on", "error", stdin=WARN)[0])
        self.assertEqual(1, run("check", "--json", "--fail-on", "error", stdin=ERROR)[0])

    def test_json_has_place_rule_reason_and_example(self):
        data = json.loads(run("check", "-", "--json", stdin=ERROR + "資料はご自由にお使いください。")[1])
        self.assertEqual({"error": 1, "warn": 1}, data["summary"])
        first, second = data["files"][0]["findings"]
        self.assertEqual(("B001", 2, 1), (first["rule"], first["line"], first["column"]))
        self.assertTrue(first["name"] and first["reason"] and first["suggestion"] and first["text"])
        self.assertTrue(second["ok_when"])

    def test_human_output_and_github_output(self):
        out = run("check", stdin=WARN)[1]
        self.assertIn("問題ない時：", out)
        self.assertIn("標準入力:2:4", out)
        self.assertTrue(run("check", "--output", "github", stdin=ERROR)[1].startswith("::error file="))

    def test_against(self):
        with tempfile.TemporaryDirectory() as d:
            before, after = Path(d, "a.txt"), Path(d, "b.txt")
            before.write_text("1月12日14時に、田中様へ3部お渡しします。", "utf-8")
            after.write_text("1月13日14時に、田中様へ3部お渡しします。", "utf-8")
            code, out, _ = run("check", str(after), "--against", str(before), "--json")
            self.assertEqual(1, code)
            self.assertEqual("number", json.loads(out)["files"][0]["changed"][0]["kind"])
            self.assertEqual(1, run("compare", str(before), str(after))[0])
            self.assertEqual(0, run("compare", str(before), str(before))[0])


class Isolated(unittest.TestCase):
    def test_runs_with_python_isolated_mode_from_another_folder(self):
        answer = '{"findings": []}'
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.txt").write_text(ERROR, "utf-8")
            Path(d, "answer.json").write_text(answer, "utf-8")
            for args, stdin in ((["check", "--json"], ERROR), (["gate"], json.dumps({"text": ERROR, "kind": "mail"})), (["review", "a.txt", "--answer", "answer.json", "--json"], "")):
                with self.subTest(args=args):
                    r = subprocess.run([sys.executable, "-I", str(RUN), *args], input=stdin.encode(), capture_output=True, cwd=d, timeout=30)
                    self.assertEqual((1, b""), (r.returncode, r.stderr))
                    self.assertIn("B001", r.stdout.decode())


class Gate(unittest.TestCase):
    def call(self, **request):
        code, out, err = run("gate", stdin=json.dumps(request, ensure_ascii=False))
        return code, json.loads(out) if out else err

    def test_errors_stop_and_warnings_are_notes(self):
        code, r = self.call(text=ERROR + "資料はご自由にお使いください。", kind="mail")
        self.assertEqual((1, 1, 1), (code, len(r["stops"]), len(r["notes"])))
        self.assertEqual({"rule", "text", "why"}, set(r["stops"][0]))
        code, r = self.call(text=WARN, kind="mail")
        self.assertEqual((0, []), (code, r["stops"]))

    def test_a_foreign_letter_is_only_a_note(self):
        code, r = self.call(text="资料をお送りします。", kind="mail")
        self.assertEqual((0, [], 1), (code, r["stops"], len(r["notes"])))
        self.assertIn("そのままで構いません", r["notes"][0]["why"])

    def test_kind_only_chooses_the_scene(self):
        text = "お送りするのが遅れ、申し訳ございません。明日お届けします！"
        self.assertEqual([], self.call(text=text, kind="dm")[1]["notes"])
        self.assertEqual(1, len(self.call(text=text, kind="form")[1]["notes"]))
        for kind in ("fax", None, 3, ["mail"]):
            self.assertEqual(0, self.call(text=text, kind=kind)[0])
        self.assertEqual(0, self.call(text="")[0])

    def test_broken_request_is_a_failure(self):
        self.assertEqual(2, run("gate", stdin="x")[0])
        self.assertEqual(2, run("gate", stdin="{}")[0])


class Mcp(unittest.TestCase):
    def test_session(self):
        calls = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_japanese", "arguments": {"text": ERROR}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "compare_meaning", "arguments": {"before": "3部", "after": "4部"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "check_japanese", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 6, "method": "nope"},
        ]
        code, out, _ = run("mcp", stdin="".join(json.dumps(c) + "\n" for c in calls))
        replies = {r["id"]: r for r in map(json.loads, out.splitlines())}
        self.assertEqual((0, {1, 2, 3, 4, 5, 6}), (code, set(replies)))
        self.assertEqual(["check_japanese", "compare_meaning"], [t["name"] for t in replies[2]["result"]["tools"]])
        self.assertEqual("B001", json.loads(replies[3]["result"]["content"][0]["text"])[0]["rule"])
        self.assertEqual("number", json.loads(replies[4]["result"]["content"][0]["text"])[0]["kind"])
        self.assertTrue(replies[5]["result"]["isError"])
        self.assertEqual(-32601, replies[6]["error"]["code"])


if __name__ == "__main__":
    unittest.main()
