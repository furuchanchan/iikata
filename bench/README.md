# 直す力の測り方

24件の依頼（[briefs.json](briefs.json)、すべて架空の内容）について、3つの文を比べます。

- A：モデルが書いたままの文。Qwen が8問、Claude が8問、GPT が8問です（GPT の8問は、以前に作った架空のメールの出力を使いました）。
- B：A を書いたモデルに「次の文章を、自然なビジネス日本語に直して。直した文章だけを出して。」とだけ頼んだもの。
- C：iikata の指示文を渡し、返ってきた直しを1件ずつ確かめてから反映したもの。

GPT が書いた文は、B も C も Claude が直します。

## 条件（2026年12月26日、コミット 5d00b83）

| 役割 | モデル |
|---|---|
| 書く・直す（手元のパソコン） | mlx-community/Qwen3-4B-Instruct-2507-4bit（50d4277）、温度0 |
| 書く・直す | claude-sonnet-5-6、effort low |
| 審査 | claude-opus-5-6、effort medium。どの文かを伏せ、並び順を問いごとに変える |

審査では、[fix_power.py](fix_power.py) の `JUDGE` の指示で誤りを1か所ずつ挙げさせ、その数を数えます。C と B の差は、問いごとの符号検定（両側、引き分けは除く）で調べます。合格の基準は p<0.05 です。

## 結果

| 書いて直したモデル | A の誤り | B の誤り | C の誤り | C のほうが少ない問い／多い問い |
|---|---|---|---|---|
| 全体（24問） | 54 | 58 | 55 | 6／2（p=0.29、差があるとは言えない） |
| Qwen3-4B-Instruct-2507（4bit、手元のパソコン、8問） | 43 | 44 | 44 | 3／2 |
| Claude Sonnet 5.6（8問） | 3 | 4 | 3 | 1／0 |
| GPT が書き、Claude Sonnet 5.6 が直す（8問） | 8 | 10 | 8 | 2／0 |

追加で、Qwen の8問を Claude Sonnet 5.6 に直させると、誤りは A が45、B が27、C が42でした。A は上の表の43と同じ文ですが、別の回に審査させたので2つずれました。審査にはこのくらいの揺れがあります。

Claude と GPT が書いたままの文には、直すところがほとんどありませんでした。小さい Qwen は、自分の文の誤りを自分では読み取れませんでした。試した Qwen は、手元で動く4Bの1つだけです。

- [results/fix_power/](results/fix_power/)：主な測定です。C のほうが少ない問いが6、多い問いが2で、p=0.29でした。**基準に届いていません。**
- [results/fix_power_extra/](results/fix_power_extra/)：主な結果を見た後に追加した測定です。Qwen が書いた8問を、B も C も Claude に直させました。C のほうが多い問いが7、少ない問いが0で、p=0.016でした。**B のほうが誤りが少ない結果です。**

`summary.json` の `tool_count_reference_only` は、iikata で数えた参考の数です。結論には使っていません。`broken_values` は、直す前と後で変わった値を機械で拾ったものです。主な測定の B では5問が挙がりました。3問は「1年→年間」「お一人→1名」のような言い換えで、残りの2問（Q1・Q3）は相手の会社名が本文から消えたものです。追加の測定の B で挙がった1問は、「株式会社ミヤコ樹脂様」の「様」が取れただけでした。どちらの B にも、日時や金額の数が変わったものはありません。C は0問です。ただし、追加の測定の C（Q8）では、機械の一覧に出ない「本日より」が消えていました。測定の後のバージョンは、日付の言葉も比べ、こうした直しを反映しません。

審査したモデルは1つだけです。

## 動かし方

```bash
python3 bench/fix_power.py write
python3 bench/fix_power.py fix
python3 bench/fix_power.py judge --name claude --command 'claude -p --model claude-opus-5-6 --effort medium'
python3 bench/fix_power.py report
```

見つける力の測定は [detection.md](detection.md) にあります。
