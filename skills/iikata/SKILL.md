---
name: iikata
description: 日本語のビジネス文（取引先へのメール、チャット、お詫び・断り、提案書、日程調整）の、敬語の誤り、相手に失礼な言い方、簡体字や直訳調などモデルの日本語の崩れを見つけ、その所だけを直す。文面を書いた後や、「敬語を見て」「失礼が無いか見て」「日本語が不自然」と頼まれた時に使う。Finds and minimally fixes keigo errors, impolite wording and LLM artifacts in Japanese business writing.
license: MIT
---

# iikata

**指摘された所だけを直す。書いていない事を足さない。** 全文を書き直すと、数字や約束が変わり、誤りが増える。

字の形で決まる誤り（簡体字、二重敬語、記号の残りなど）は道具が見つける。文脈で決まる誤り（上から目線、負担の決めつけ、尊敬と謙譲の取り違えなど）は、あなたが読んで挙げる。どちらの直しも、道具が1件ずつ確かめてから当てる。

道具は `scripts/run.py`（Python 3.11 以上、ほかの部品は不要）。以下の場所は、この Skill のフォルダから見た物。

## 手順

1. 場面に合う参考を1つだけ選ぶ。メール `references/mail.md`、チャット `references/chat.md`、お詫び・断り `references/apology.md`、提案書 `references/proposal.md`、日程調整 `references/schedule.md`。

2. 指示文を出し、それに従って本文を読み、答えの JSON を `answer.json` に書く。直した全文は書かない。

   ```bash
   python3 scripts/run.py prompt 文.txt --note references/mail.md
   ```

   返信を点検する時は、相手のメールも `--reply-to 相手のメール.txt` で渡す（手順3の `review` にも同じ物を付ける）。答えていない質問・頼み事が「答え漏れ」（Q1）として挙がる。

3. 道具の指摘と合わせて、1つの一覧にする。本文に無い字を挙げた物と、数字・日時・固有名詞・否定が変わる直しは、ここで外れる。

   ```bash
   python3 scripts/run.py review 文.txt --answer answer.json --json > findings.json
   ```

4. 直しを当てる。元の文を残しておき、最後に比べる。

   ```bash
   cp 文.txt 直す前.txt
   python3 scripts/run.py apply 文.txt --findings findings.json --write
   python3 scripts/run.py check 文.txt --against 直す前.txt
   ```

## 決まり

- 「誤り」は直す。「注意」は、添えてある「問題ない時」に当たれば直さない。
- 簡体字や外国の文字の「注意」（A105・A106）は、道具では直らない。固有の名前や外国語の表記ならそのまま残し、混ざった字に見える時は、利用者に確かめる。
- 直しが外れた指摘は、値を変えない形に作り直すか、利用者に伝える。道具を通さずに書き換えない。
- 候補の日時や理由など、書き手しか知らない事が足りない時は、本文に足さず、利用者に聞く。
- 「答え漏れ」は、道具では直らない。答えを作らず、相手の質問を見せて利用者に聞く。
- 直した所を「前 → 後」で利用者に見せる。変えていない文の説明はしない。
