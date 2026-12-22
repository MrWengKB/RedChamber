"""從中文維基百科「紅樓夢」「曹雪芹」條目（繁體）截取導言及指定章節，存入 source/。

用法： python3 scripts/about.py <已下載的 https://zh.wikipedia.org/zh-hant/红楼梦 或 /曹雪芹 網頁>
需要 beautifulsoup4。about.html、caoxueqin.html 由 scripts/build.py 依 source/ 中同名檔生成。
只收正文、清單與表格；連結只留文字，圖片、資訊框、腳註和維護模板一律刪去。
"""
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment

KEEP = {"h2", "h3", "h4", "p", "ul", "ol", "li", "table", "tbody", "tr", "th", "td",
        "caption", "b", "i", "br", "dl", "dt", "dd", "blockquote", "sub", "sup"}
DROP = ("style, script, link, meta, figure, .hatnote, .ambox, .infobox, table.metadata, "
        "sup.reference, sup.noprint, .noprint, .mw-editsection, .navbox, .gallery, .thumb, "
        ".ilh-comment, [style*='display:none'], [style*='display: none']")
# 條目名（wgPageName）→ (輸出檔, 此章節起不收, 只留標題、另連站內頁面的小節)；標題之 id 為原文寫法
PAGES = {
    "红楼梦": ("about.html", "红学", {}),
    "曹雪芹": ("caoxueqin.html", "傳說",
            {"《紅樓夢》": '<p>詳見<a href="about.html">關於《紅樓夢》</a>。</p>'}),
}


# 條目原文的文字校正：(輸出檔, 原文, 校正後)
FIXES = [("caoxueqin.html", "洩對世道的不滿", "發洩對世道的不滿")]


def main(path):
    src = Path(path).read_text(encoding="utf-8")
    soup = BeautifulSoup(src, "html.parser")
    content = soup.select_one("#mw-content-text .mw-parser-output")
    rev = re.search(r'"wgRevisionId":(\d+)', src).group(1)
    name, end, linked = PAGES[re.search(r'"wgPageName":"([^"]+)"', src).group(1)]
    for el in content.select(DROP):
        el.decompose()
    for c in content.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()

    out = []
    skip = False
    for el in content.find_all(recursive=False):
        if el.find(id=end):
            break
        heading = el.find(["h2", "h3", "h4"])
        if heading:
            skip = heading.get("id") in linked
            if skip:
                out += [el, linked.pop(heading["id"])]
        if skip:
            continue
        out.append(el)
    else:
        sys.exit("找不到結束章節")
    if linked:
        sys.exit(f"找不到小節：{'、'.join(linked)}")

    frag = BeautifulSoup("".join(str(e) for e in out), "html.parser")
    for el in frag.find_all(True):
        if el.name == "a" and el.get("href") == "about.html":
            el.attrs = {"href": "about.html"}  # 唯一保留的連結：站內頁面
        elif el.name not in KEEP:
            el.unwrap()
        else:
            el.attrs = {k: v for k, v in el.attrs.items() if k in ("colspan", "rowspan")}
    html = str(BeautifulSoup(str(frag), "html.parser"))
    html = re.sub(r"<(p|li)>\s*</\1>", "", html)
    html = re.sub(r"\n\s*\n+", "\n", html).strip()
    for target_name, old, new in FIXES:
        if target_name == name:
            if html.count(old) != 1:
                sys.exit(f"校正位置不符：{old}")
            html = html.replace(old, new)
    target = Path(__file__).resolve().parent.parent / "source" / name
    target.write_text(f"<!-- revision {rev} -->\n{html}\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
