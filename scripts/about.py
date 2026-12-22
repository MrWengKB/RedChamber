"""從中文維基百科「紅樓夢」條目（繁體）截取導言及指定章節，存為 source/about.html。

用法： python3 scripts/about.py <已下載的 https://zh.wikipedia.org/zh-hant/红楼梦 網頁>
需要 beautifulsoup4。about.html 由 scripts/build.py 依 source/about.html 生成。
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
END = "红学"  # 此章節起不收（標題之 id 為原文寫法）


def main(path):
    src = Path(path).read_text(encoding="utf-8")
    soup = BeautifulSoup(src, "html.parser")
    content = soup.select_one("#mw-content-text .mw-parser-output")
    rev = re.search(r'"wgRevisionId":(\d+)', src).group(1)
    for el in content.select(DROP):
        el.decompose()
    for c in content.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()

    out = []
    for el in content.find_all(recursive=False):
        if el.find(id=END):
            break
        out.append(el)
    else:
        sys.exit("找不到結束章節")

    frag = BeautifulSoup("".join(str(e) for e in out), "html.parser")
    for el in frag.find_all(True):
        if el.name not in KEEP:
            el.unwrap()
        else:
            el.attrs = {k: v for k, v in el.attrs.items() if k in ("colspan", "rowspan")}
    html = str(BeautifulSoup(str(frag), "html.parser"))
    html = re.sub(r"<(p|li)>\s*</\1>", "", html)
    html = re.sub(r"\n\s*\n+", "\n", html).strip()
    target = Path(__file__).resolve().parent.parent / "source" / "about.html"
    target.write_text(f"<!-- revision {rev} -->\n{html}\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
