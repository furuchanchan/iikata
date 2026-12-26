"""手元のモデルに、指示文の一覧をまとめて渡す。uvx --from mlx-lm python local_llm.py MODEL in.json out.json"""
import json
import sys

from mlx_lm import generate, load

model, tokenizer = load(sys.argv[1])
prompts = json.load(open(sys.argv[2], encoding="utf-8"))
out = {}
for key, text in prompts.items():
    chat = tokenizer.apply_chat_template([{"role": "user", "content": text}], add_generation_prompt=True)
    out[key] = generate(model, tokenizer, prompt=chat, max_tokens=1200)  # 温度は0（毎回同じ答え）
json.dump(out, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
