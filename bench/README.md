# 直す力の測り方

24の依頼（[briefs.json](briefs.json)、すべて作り物）について、3つの文を比べます。

- A：モデルが書いた素の文。Qwen 8問、Claude 8問、GPT 8問（GPT の8問は、前に作った作り物の出力を使う）
- B：A を書いたモデルに「次の文章を、自然なビジネス日本語に直して。直した文章だけを出して。」とだけ頼んだ物
- C：この道具の指示文を渡し、返ってきた直しを1件ずつ確かめて当てた物

GPT が書いた文は、B も C も Claude が直します。

## 条件（2026年12月26日、版 5d00b83）

| 役 | モデル |
|---|---|
| 書く・直す（手元） | mlx-community/Qwen3-4B-Instruct-2507-4bit（50d4277）、温度0 |
| 書く・直す | claude-sonnet-5-6、effort low |
| 審査 | claude-opus-5-6、effort medium。版を伏せ、並びを問いごとに変える |

審査は [fix_power.py](fix_power.py) の `JUDGE` の指示で、誤りを1か所ずつ挙げ、その数を数えます。C と B の差は、問いごとの符号検定（両側、引き分けは除く）で見ます。合格の線は p<0.05 です。

## 結果

| 書いて直したモデル | A の誤り | B の誤り | C の誤り | C が少ない問い／多い問い |
|---|---|---|---|---|
| 全部（24問） | 54 | 58 | 55 | 6／2（p=0.29、差があるとは言えない） |
| Qwen3-4B-Instruct-2507（4bit、手元、8問） | 43 | 44 | 44 | 3／2 |
| Claude Sonnet 5.6（8問） | 3 | 4 | 3 | 1／0 |
| GPT が書き、Claude Sonnet 5.6 が直す（8問） | 8 | 10 | 8 | 2／0 |

追加で、Qwen の8問を Claude Sonnet 5.6 に直させると、誤りは A 45、B 27、C 42 でした。A は上の表の43と同じ文です。別の回に審査させたので、同じ文でも2つずれました。審査にはこのくらいのゆれがあります。

Claude と GPT の素の文には、直す所がほとんどありませんでした。小さい Qwen は、自分の文の誤りを自分では読み取れませんでした。試した Qwen は手元で動く4Bの1つだけです。

- [results/fix_power/](results/fix_power/)：主な測り。C が少ない問い6、多い問い2、p=0.29。**線に届いていません。**
- [results/fix_power_extra/](results/fix_power_extra/)：主な結果を見た後に足した測り。Qwen が書いた8問を、B も C も Claude に直させた物。C が多い問い7、少ない問い0、p=0.016。**B の方が誤りが少ない。**

`summary.json` の `tool_count_reference_only` は、この道具で数えた参考の数です。結論には使っていません。`broken_values` は、前と後で変わった値を機械で拾った物です。主な測りの B では5問が挙がりました。3問は「1年→年間」「お一人→1名」のような言い換え、2問（Q1・Q3）は相手の会社名が本文から消えた物です。追加の測りの B で挙がった1問は「株式会社ミヤコ樹脂様」の「様」が取れただけです。どちらの B にも、日時や金額の数が変わった物はありません。C は0問です。ただし、追加の測りの C（Q8）では、機械の一覧に出ない「本日より」が消えていました。測りの後の版は、日付の言葉も比べ、こうした直しを当てません。

審査は1つのモデルだけです。

## 動かし方

```bash
python3 bench/fix_power.py write
python3 bench/fix_power.py fix
python3 bench/fix_power.py judge --name claude --command 'claude -p --model claude-opus-5-6 --effort medium'
python3 bench/fix_power.py report
```

見つける力の測りは [detection.md](detection.md) にあります。
