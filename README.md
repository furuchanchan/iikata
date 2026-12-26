# kotobazukai

日本語のビジネス文の、言葉遣いの誤りとモデルの日本語の崩れを見つける道具です。Python 3.11 以上で動き、ほかの部品は要りません。

```console
$ echo '弊社が資料をご覧になりました。' | kotobazukai check
```

終了コードは、0＝指摘なし、1＝指摘あり、2＝道具の失敗です。`--json` で JSON、`--fail-on error` で「誤り」だけを失敗にします。
