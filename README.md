# 脂硯齋重評石頭記

《脂硯齋重評石頭記》八十回正文及甲戌、己卯、庚辰、蒙府、戚序諸本脂批的閱讀網站，附錄程甲本後四十回。

- 正文黑色；各本批語分色顯示（甲戌紅、己卯赭、庚辰紫、蒙府綠、戚序褐、他本／未詳青綠），可於頁面上方開關，設定會記住。
- 批語前以方頭括號標明位置：【眉】【側】【夾】【回前】【回末】等。
- 文本來源：[維基文庫《脂硯齋重評石頭記》](https://zh.wikisource.org/wiki/脂硯齋重評石頭記)、[維基文庫《紅樓夢》](https://zh.wikisource.org/wiki/紅樓夢)（後四十回），CC BY-SA 4.0。

## 重新生成

```sh
python3 scripts/fetch.py   # 下載維基文庫原始碼到 source/
python3 scripts/build.py   # 生成 index.html、xu.html、fanli.html、chapters/、appendix/
```

詩詞聯賦頁面（`shici.html`、`shici/`）由同一腳本依 `scripts/shici.txt` 從凡例及各回頁面截取生成，收前八十回的正文詩詞聯賦及批語詩（作者標為「批書人」）。

「關於《紅樓夢》」（`about.html`）的內容取自中文維基百科「紅樓夢」條目（CC BY-SA 4.0）的導言及「作者」至「版本」各節，存於 `source/about.html`。更新時先下載 `https://zh.wikipedia.org/zh-hant/红楼梦`，再執行 `python3 scripts/about.py <下載的網頁>`，然後重新生成。

「曹雪芹」（`caoxueqin.html`）同此做法，取條目導言及「家世」至「遺物」各節，存於 `source/caoxueqin.html`；其中「《紅樓夢》」一節不抄錄，改連 `about.html`。下載 `https://zh.wikipedia.org/zh-hant/曹雪芹` 後執行同一指令。
