"""依 scripts/shici.txt 從已生成的各回頁面截取詩詞聯賦原文（不含批語與校注）。"""
import re
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
HAN = r"\u3400-\u9fff\U00020000-\U0003ffff"
# 比對時忽略的異體字差別
VARIANTS = str.maketrans("鐘為爲裡裏著閒啓恒嘆歎烟煙峯羣胜衆飮灾冢塚系繫鉴憐係",
                         "鍾为为里里着閑啟恆叹叹烟烟峰群勝眾飲災冢冢系系鑒怜系")


class Body(HTMLParser):
    """取出 <article> 中的正文段落。"""

    def __init__(self):
        super().__init__()
        self.paras, self.stack, self.skip, self.cur, self.on = [], [], 0, None, False
        self.notes, self.spans = [], []  # 批語各條；目前所在的各層 <span> 類別

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if tag == "article":
            self.on = True
        if not self.on:
            return
        if tag in ("span", "sup"):
            kind = "note" if tag == "sup" or cls in ("note", "mk") else "c" if cls.startswith("c ") else ""
            self.spans.append(kind)
            if kind == "c":
                self.notes.append("")
        if tag == "br":
            if not self.skip and self.cur is not None:
                self.flush()
                self.cur = ""
            return
        if tag in ("span", "sup", "h1", "strong", "a"):
            skip = tag in ("sup", "h1") or (tag == "span" and (cls.startswith("c ") or cls == "note"))
            self.stack.append(skip)
            self.skip += skip
        if tag in ("p", "div") and not self.skip:
            self.flush()
            self.cur = ""

    def handle_endtag(self, tag):
        if tag == "article":
            self.flush()
            self.on = False
        if tag in ("span", "sup") and self.spans:
            self.spans.pop()
        if tag in ("span", "sup", "h1", "strong", "a") and self.stack:
            self.skip -= self.stack.pop()
        if tag in ("p", "div") and not self.skip:
            self.flush()

    def handle_data(self, data):
        if self.on and "c" in self.spans and "note" not in self.spans:
            self.notes[-1] += data
        if self.on and self.cur is not None and not self.skip:
            self.cur += data

    def flush(self):
        if self.cur is not None and self.cur.strip(" 　\n"):
            self.paras.append(self.cur.strip(" 　\n"))
        self.cur = None


def norm(s):
    """只留漢字，並記下各字在原文中的位置。"""
    pairs = [(c.translate(VARIANTS), i) for i, c in enumerate(s) if re.match(f"[{HAN}]", c)]
    return "".join(c for c, _ in pairs), [i for _, i in pairs]


def clauses(line):
    return [len(x) for x in re.split(f"[^{HAN}]+", line) if x]


def cut(raw, start, end):
    text, idx = norm(raw)
    i = text.find(norm(start)[0])
    assert i >= 0, ("找不到起句", start)
    begin = idx[i]
    if end:
        key = norm(end)[0]
        j = text.find(key, i)
        assert j >= 0, ("找不到止句", start, end)
        stop = idx[j + len(key) - 1] + 1
    else:
        stop = raw.find("\n", begin)
        stop = len(raw) if stop < 0 else stop
        first = clauses(raw[begin:stop])
        while stop < len(raw):  # 整齊的詩：連取下面句式相同的行
            nxt = raw.find("\n", stop + 1)
            nxt = len(raw) if nxt < 0 else nxt
            line = raw[stop + 1:nxt]
            cl = clauses(line)
            if not (first and first[0] in (5, 7) and len(cl) == 2 and set(cl) == set(first)
                    and not re.search("[「」：]", line)):
                break
            stop = nxt
    while stop < len(raw) and raw[stop] in "。！？，；」』》…":
        stop += 1
    text = raw[begin:stop].rstrip("，")
    for left, right in ("「」", "『』"):  # 去掉從對話中截取時多出的下引號
        while text.endswith(right) and text.count(right) > text.count(left):
            text = text[:-1].rstrip("，")
    return text


def load(root):
    """回傳依回目及出現先後排列的條目。回數 0 為凡例。"""
    cache, items = {}, []
    rows = (HERE / "shici.txt").read_text(encoding="utf-8").splitlines()
    for order, row in enumerate(rows):
        if not row or row.startswith("#"):
            continue
        n, title, author, start, end, full = row.split("|")
        n = int(n)
        if n not in cache:
            p = Body()
            page = f"chapters/{n:02d}.html" if n else "fanli.html"
            p.feed((root / page).read_text(encoding="utf-8"))
            cache[n] = ("\n".join(p.paras), "\n".join(x.strip(" 　\n") for x in p.notes))
        body, notes = cache[n]
        note = author.startswith("批書人")
        if note:
            # 批語按句分行
            text = re.sub(r"([。！？])[ 　]*(?=[^\n」』])", "\\1\n", cut(notes, start, end))
            text = re.sub(r"\n[ 　\n]+", "\n", text)
            front = "回前" in title
            pos = (-10_000 if front else 10_000_000) + order
        else:
            text = cut(body, start, end)
            pos = body.find(text)
        if full:  # 只收詩句：以手錄文字取代截取結果，次序仍按起句位置
            text = full.replace("/", "\n")
        items.append({"chapter": n, "title": title, "author": author, "text": text, "pos": pos})
    items.sort(key=lambda x: (x["chapter"], x["pos"]))
    return items
