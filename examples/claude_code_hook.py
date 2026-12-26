"""Claude Code の hook の例。書いた .md / .txt / .html に誤りがあれば、Claude に知らせて直させる。

.claude/settings.json：
{"hooks": {"PostToolUse": [{"matcher": "Write|Edit", "hooks": [
  {"type": "command", "command": "python3 /path/to/claude_code_hook.py"}]}]}}
"""
import json
import subprocess
import sys

path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
if not path.endswith((".md", ".txt", ".html")):
    sys.exit(0)
done = subprocess.run(["kotobazukai", "check", "--fail-on", "error", path], capture_output=True, text=True)
if done.returncode == 1:
    print("言葉遣いの指摘です。「誤り」の所だけを直し、ほかの文と数字は変えないでください。\n" + done.stdout, file=sys.stderr)
    sys.exit(2)  # 2 で終わると、標準エラーが Claude に渡る
if done.returncode:
    print("kotobazukai が動きませんでした：" + done.stderr, file=sys.stderr)
    sys.exit(1)
