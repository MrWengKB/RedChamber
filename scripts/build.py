#!/usr/bin/env python3
"""從維基文庫原始碼（source/*.json）生成《脂硯齋重評石頭記》靜態網站。

用法： python3 scripts/build.py
原始碼由 scripts/fetch.py 下載到 source/。
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source"
GA_ID = "G-LVJJ4GY9FC"
# 靜態資源版本號（內容雜湊），避免瀏覽器快取舊樣式
import hashlib
sys.dont_write_bytecode = True
import shici
ASSET_V = hashlib.md5(b"".join((ROOT / f).read_bytes() for f in ("style.css", "js/main.js", "scripts/build.py", "scripts/shici.py", "scripts/shici.txt", "source/about.html", "source/caoxueqin.html"))).hexdigest()[:8]

CN_NUM = "一二三四五六七八九"


def cn(n):
    """1..120 -> 一 .. 一百二十"""
    if n == 100:
        return "一百"
    if n > 100:
        r = n - 100
        return "一百" + ("零" + cn(r) if r < 10 else ("一" if r < 20 else "") + cn(r))
    if n < 10:
        return CN_NUM[n - 1]
    t, u = divmod(n, 10)
    s = ("" if t == 1 else CN_NUM[t - 1]) + "十"
    return s + (CN_NUM[u - 1] if u else "")


# ---------------------------------------------------------------- 版本與位置

EDITIONS = [
    # key, 名稱, 識別字（長者在前）
    ("jiaxu", "甲戌本", ["甲戌", "甲"]),
    ("jimao", "己卯本", ["己卯", "已卯", "己"]),
    ("gengchen", "庚辰本", ["庚辰", "庚", "辰"]),
    ("mengfu", "蒙府本", ["蒙府", "蒙"]),
    ("qixu", "戚序本", ["戚序", "戚本", "戚", "有正"]),
    ("other", "他本／未詳", ["夢稿", "夢", "楊", "覺", "舒", "列", "靖", "鄭", "該", "脂"]),
]
ED_ORDER = [k for k, _, _ in EDITIONS]
ED_TOKENS = sorted(
    [(tok, key) for key, _, toks in EDITIONS for tok in toks], key=lambda x: -len(x[0])
)

POSITIONS = [
    # 識別字, 顯示標記
    ("墨筆眉批", "眉"), ("眉批", "眉"), ("眉", "眉"),
    ("側批", "側"), ("侧批", "側"), ("旁批", "側"), ("側", "側"), ("侧", "側"),
    ("雙行夾批", "夾"), ("行夾批", "夾"), ("夾批", "夾"), ("夹批", "夾"), ("雙", "夾"), ("夾", "夾"), ("夹", "夾"),
    ("回前總批", "回前"), ("回前總評", "回前"), ("回前批", "回前"),
    ("回前詩", "回前詩"), ("回前詞", "回前詞"), ("回前", "回前"),
    ("回末總批", "回末"), ("回末總評", "回末"), ("回後總評", "回末"), ("回末", "回末"), ("回尾", "回末"),
    ("總批", "總"), ("總評", "總"),
    ("墨批", "批"), ("批語", "批"), ("批", "批"),
]
POS_TOKENS = sorted(POSITIONS, key=lambda x: -len(x[0]))

LABEL_CHARS = set("".join(t for t, _ in ED_TOKENS) + "".join(t for t, _ in POS_TOKENS) + "、，,本前 　")
SEG_START = re.compile(r"(?:^|(?<=[。！？」』\]］】）)…\s]))\s*([^：:【】。！？「」<>]{1,16}?)[：:]")


def parse_label(label):
    """回傳 (editions[], position) 或 None。"""
    lab = re.sub(r"\s+", "", label)
    if not lab or any(ch not in LABEL_CHARS for ch in lab):
        return None
    eds, pos = [], None
    i = 0
    while i < len(lab):
        for tok, key in ED_TOKENS:
            if lab.startswith(tok, i):
                if key not in eds:
                    eds.append(key)
                i += len(tok)
                break
        else:
            for tok, p in POS_TOKENS:
                if lab.startswith(tok, i):
                    pos = pos or p
                    i += len(tok)
                    break
            else:
                if lab[i] in "、，,本前":
                    i += 1
                else:
                    return None
    if not eds:
        return None
    return eds, pos or "批"


HOLD = []
LAST = {"eds": ["other"]}
STATS = {"comments": 0, "unlabelled": 0, "by_ed": {}}
UNLABELLED_SAMPLES = []


def render_comment_block(inner):
    """inner: 方頭括號內的文字（可能含多版本多段）。回傳 HTML。"""
    # 標籤後附有校注者（如「甲戌墨筆眉批〔…〕：」），把校注移到冒號後
    inner = re.sub(r'^([^：:<]{1,16})(<span class="note">.*?</span>)[：:]', r"\1：\2", inner)
    inner = re.sub(r"^(庚辰批語)　", r"\1：", inner)
    # 找出段落起點
    segs = []
    pos = 0
    starts = []
    for m in SEG_START.finditer(inner):
        if parse_label(m.group(1)) is not None:
            starts.append(m)
    if not starts or starts[0].start() > 0 and inner[: starts[0].start()].strip():
        # 開頭沒有可辨識的標籤
        head_end = starts[0].start() if starts else len(inner)
        segs.append((["other"], "批", inner[:head_end].strip(), True))
    for k, m in enumerate(starts):
        end = starts[k + 1].start() if k + 1 < len(starts) else len(inner)
        eds, p = parse_label(m.group(1))
        eds = sorted(eds, key=ED_ORDER.index)
        segs.append((eds, p, inner[m.end():end].strip(), False))
    out = []
    for eds, p, text, unl in segs:
        if not text:
            continue
        STATS["comments"] += 1
        if unl:
            STATS["unlabelled"] += 1
            if len(UNLABELLED_SAMPLES) < 40:
                UNLABELLED_SAMPLES.append(text[:40])
        for e in eds:
            STATS["by_ed"][e] = STATS["by_ed"].get(e, 0) + 1
        LAST["eds"] = eds
        out.append(
            f'<span class="c ed-{eds[0]}" data-eds="{" ".join(eds)}">'
            f'<span class="mk">【{p}】</span>{text}</span>'
        )
    return "".join(out)


OPEN = {"eds": None}  # 跨模板未閉合的【…】（維基文庫有時把一條長批拆在幾個模板裡）


def cont_span(text, eds):
    STATS["comments"] += 0
    return f'<span class="c ed-{eds[0]}" data-eds="{" ".join(eds)}">{text}</span>'


def render_comment_template(content):
    """{{~|...}} 內容：可能是若干【…】、未閉合的【…、上一模板批語的延續，或無括號的文字。"""
    out = []
    buf = None
    for part in re.split(r"(【|】)", content):
        if part == "【":
            buf = ""
            OPEN["eds"] = None
        elif part == "】":
            if buf is not None:
                out.append(render_comment_block(buf))
                buf = None
            OPEN["eds"] = None
        elif buf is not None:
            buf += part
        elif OPEN["eds"]:
            if part.strip():
                out.append(cont_span(part, OPEN["eds"]))
        elif part.strip().startswith(("（", "(")):
            out.append(f'<span class="note">{part.strip()}</span>')  # 整理者校記
        elif part.strip():
            # 無版本標記的批語模板（如第四回甲戌本回前「題曰」詩）
            out.append(f'<span class="c ed-other plain" data-eds="other">{part}</span>')
    if buf is not None:
        out.append(render_comment_block(buf))
        OPEN["eds"] = LAST["eds"]
    return "".join(out)


# ---------------------------------------------------------------- 維基語法

def strip_header(wt):
    m = re.match(r"\s*\{\{header(.*?)\n\}\}", wt, re.S)
    section = ""
    if m:
        sm = re.search(r"\|\s*section\s*=\s*(.*)", m.group(1))
        if sm:
            section = sm.group(1).strip()
        wt = wt[m.end():]
    section = re.sub(r"-\{(.*?)\}-", r"\1", section)
    section = re.sub(r"\{\{~+\|[^{}]*\}\}", "", section)
    return wt, re.sub(r"'''", "", section).strip()


def zh_variant(m):
    """-{zh:餘;zh-hant:餘;zh-hans:馀;}- 之類取繁體；其餘原樣取出。"""
    hant = re.search(r"zh-hant:([^;]*)", m.group(1))
    return hant.group(1) if hant else m.group(1)


def convert(wt, footnotes, chapter_title=None):
    OPEN["eds"] = None
    wt = re.sub(r"==\s*注[释釋]\s*==", "", wt)
    wt = re.sub(r"<references\s*/>", "", wt)
    wt = re.sub(r"\{\{Footer\}\}", "", wt)
    wt = re.sub(r'<font style="display:none">.*?</font>', "", wt, flags=re.S)
    wt = re.sub(r"<!--.*?-->", "", wt, flags=re.S)
    wt = re.sub(r"-\{(.*?)\}-", zh_variant, wt)                  # 繁簡轉換標記
    wt = re.sub(r"\[\[(?:File|Image|文件)(?::|%3A)[^\]]*\]\]", "", wt)  # 掃描頁連結
    wt = re.sub(r"<poem[^>]*>", "<poem>", wt)
    wt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wt)

    # <ref> 注釋
    def ref(m):
        footnotes.append(m.group(1).strip())
        n = len(footnotes)
        return f'<sup class="fn"><a href="#fn{n}" id="fr{n}">{n}</a></sup>'

    wt = re.sub(r"<ref[^>/]*>(.*?)</ref>", ref, wt, flags=re.S)
    wt = re.sub(r"<ref[^>]*/>", "", wt)

    # 由內而外處理模板
    def tmpl(m):
        body = m.group(1)
        name, _, arg = body.partition("|")
        name = name.strip()
        if name == "gap":
            return "　　"
        if name in ("~", "~~"):
            HOLD.append(render_comment_template(arg))
            return f"\x00{len(HOLD)-1}\x00"
        if name == "*":
            return f'<span class="note">〔{arg}〕</span>'
        if name == "另":
            return arg.split("|")[0]
        if name == "center":
            if chapter_title and re.sub(r"[\s　']", "", arg).startswith(chapter_title):
                return ""
            return f'<div class="center">{arg}</div>'
        return arg or ""

    prev = None
    while prev != wt:
        prev = wt
        wt = re.sub(r"\{\{([^{}]*)\}\}", tmpl, wt)

    # 模板外的【…】批語（如凡例）
    # 模板外的【…】批語（如凡例）。無標籤的段落視為上一段批語的延續（同版本，不重複位置標記）
    last = {}

    def bare(m):
        inner = m.group(1)
        inner = re.sub(r"\n:+", "\n", inner)
        inner = re.sub(r"^(庚辰批語)　", r"\1：", inner)
        sm = SEG_START.match(inner)
        lab = parse_label(sm.group(1)) if sm else None
        if lab:
            eds, _ = lab
            last["eds"] = sorted(eds, key=ED_ORDER.index)
            HOLD.append(render_comment_block(inner))
        elif last:
            eds = last["eds"]
            STATS["comments"] += 1
            HOLD.append(f'<span class="c ed-{eds[0]}" data-eds="{" ".join(eds)}">{inner}</span>')
        else:
            return m.group(0)
        return f"\x00{len(HOLD)-1}\x00"

    wt = re.sub(r"【([^【】]*)】", bare, wt)

    wt = re.sub(r"'''(.*?)'''", r"<strong>\1</strong>", wt)
    wt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wt)
    wt = re.sub(r"<sub>(.*?)</sub>", r'<span class="sub">\1</span>', wt, flags=re.S)
    wt = re.sub(r"</?center>", lambda m: "\n<div class=\"center\">" if m.group(0) == "<center>" else "</div>\n", wt)

    # 詩：保留換行
    def poem(m):
        lines = [l.rstrip() for l in m.group(1).strip("\n").split("\n")]
        return '\n<p class="poem">' + "<br>".join(lines) + "</p>\n"

    wt = re.sub(r"<poem>(.*?)</poem>", poem, wt, flags=re.S)

    # 段落
    wt = re.sub(r"<br\s*/?>\s*\n", "\n", wt)
    wt = re.sub(r"<br\s*/?>", "\n", wt)
    out = []
    for line in wt.split("\n"):
        s = line.rstrip()
        if not s.strip(" 　"):
            continue
        if s.startswith("<p class=\"poem\">") or s.startswith("<div"):
            out.append(s)
            continue
        cls = ""
        if s.startswith("::") or s.startswith(":"):
            s = s.lstrip(":")
            cls = ' class="indent"'
        if not cls and not re.sub(r"\x00\d+\x00|[\s　]", "", s):
            cls = ' class="cp"'
        out.append(f"<p{cls}>{s}</p>")
    res = "\n".join(out)
    res = res.replace("曰", '<span class="yue">曰</span>')  # 正文「曰」改用 Shippori Mincho，免與「日」混淆（批語在佔位符中，不受影響）
    while "\x00" in res:
        res = re.sub(r"\x00(\d+)\x00", lambda m: HOLD[int(m.group(1))].replace("\n", "<br>"), res)
    return res


# ---------------------------------------------------------------- 頁面

def ga():
    return f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());window['ga-disable-' + (location.hostname.endsWith('mrwengkb.com') ? 'G-LVJJ4GY9FC' : 'G-LTPG53P95H')] = true;gtag('config','{GA_ID}');</script>"""


def toggles():
    items = "".join(
        f'<label class="tg ed-{k}"><input type="checkbox" data-ed="{k}" checked><span>{name}</span></label>'
        for k, name, _ in EDITIONS
    )
    items += '<label class="tg tg-note"><input type="checkbox" data-ed="note" checked><span>校注</span></label>'
    return ('<span class="tg-wrap"><button type="button" class="tg-open" aria-expanded="false">批語 ▾</button>'
            f'<div class="toggles" role="group" aria-label="批語開關">{items}'
            '<div class="tg-btns"><button type="button" class="tg-all" data-all="1">全開</button>'
            '<button type="button" class="tg-all" data-all="0">全關</button></div></div></span>')


FOOT = """<p>正文及批語錄自<a href="https://zh.wikisource.org/wiki/%E8%84%82%E7%A1%AF%E9%BD%8B%E9%87%8D%E8%A9%95%E7%9F%B3%E9%A0%AD%E8%A8%98">維基文庫《脂硯齋重評石頭記》</a>，依 <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hant">CC BY-SA 4.0</a> 授權使用。</p>
<p>「怡紅快綠」背景圖及閒章由站長指引 ChatGPT 生成。</p>
<p>題圖取自<a href="https://zh.wikisource.org/wiki/File:%E4%B9%BE%E9%9A%86%E7%94%B2%E6%88%8C%E8%84%82%E7%A0%9A%E6%96%8B%E9%87%8D%E8%AF%84%E7%9F%B3%E5%A4%B4%E8%AE%B0.%E4%B8%8B%E5%86%8C.%E6%B8%85.%E6%9B%B9%E9%9B%AA%E8%8A%B9%E8%91%97.1961%E5%B9%B4%E8%83%A1%E9%80%82%E5%BD%B1%E5%8D%B0%E6%9C%AC.pdf">維基文庫</a>，字為胡適所題。</p>"""


def page(title, body, prefix="", nav="", with_toggles=True, desc="", logo=True, topnav="", foot=""):
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{html.escape(desc or title)}">
<link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;500;700&display=swap" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@500&text=%E6%9B%B0&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{prefix}style.css?v={ASSET_V}">
{ga()}
</head>
<body data-root="{prefix}"{' class="home"' if not logo else ""}>
<div class="seal" aria-hidden="true"></div>
{('<header class="top"><a class="home" href="' + prefix + 'index.html"><img src="' + prefix + 'img/title.svg" alt="脂硯齋重評石頭記"></a></header>') if logo else ""}
{('<div class="bar-sentinel"></div><div class="bar"><div class="bar-in">' + topnav.replace("<!--CTRL-->", toggles() if with_toggles else "") + '</div></div>') if topnav else ""}
<main>
{body.replace("<!--CTRL-->", "")}
</main>
<footer class="foot">
{foot or FOOT}
</footer>
<script src="{prefix}js/toc.js?v={ASSET_V}"></script>
<script src="{prefix}js/main.js?v={ASSET_V}"></script>
</body>
</html>
"""


def footnote_html(fns):
    if not fns:
        return ""
    items = "".join(f'<li id="fn{i}">{t} <a href="#fr{i}" class="back">↩</a></li>' for i, t in enumerate(fns, 1))
    return f'<section class="footnotes note-block"><h2>注釋</h2><ol>{items}</ol></section>'


# 原文校正：同一人連續說話被誤斷為兩段引號者，去掉中間的「」「」
# (檔案, 前文, 後文)：把「前文」」(批語)「後文」合為一句
QUOTE_FIXES = [
    ("14.json", "我再坐一坐兒。", "好狠心的嫂子！"),        # 第十二回
    ("18.json", "還不會用人？", "偏你又怕他不在行了。"),      # 第十六回
    ("21.json", "還有知識。", "等我化成一股輕煙"),            # 第十九回
    ("24.json", "這一齣戲熱鬧不熱鬧。", "是一套北《點絳唇》"),  # 第二十二回
    ("24.json", "我原是給你們取笑的，", "拿我比戲子取笑。"),    # 第二十二回
]


def load(n):
    wt = load_path(SRC / f"{n:02d}.json")
    for name, a, b in QUOTE_FIXES:
        if name == f"{n:02d}.json":
            t = r"((?:\{\{~~?\|[^{}]*\}\})*)"
            wt, k = re.subn(re.escape(a) + t + "」" + t + "「" + re.escape(b), a + r"\1\2" + b, wt)
            assert k == 1, (name, a)
    return wt


def load_path(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    pages = data["query"]["pages"]
    p = pages[0] if isinstance(pages, list) else next(iter(pages.values()))
    rev = p["revisions"][0]
    return rev["slots"]["main"]["content"] if "slots" in rev else rev["*"]


def couplet(title):
    """回目上下聯分兩行"""
    parts = [p for p in re.split(r"[\s　]+", title) if p]
    return "".join(f'<span class="ln">{p}</span>' for p in parts)


def pager(prev, nxt, prefix):
    a = f'<a href="{prev[0]}">← {prev[1]}</a>' if prev else "<span></span>"
    b = f'<a href="{nxt[0]}">{nxt[1]} →</a>' if nxt else "<span></span>"
    return f'<nav class="pager">{a}<span class="mid"><a href="{prefix}index.html" class="toc-open">目錄 ▾</a><!--CTRL--></span>{b}</nav>'


CLAUSE = re.compile(r"[^，。！？；\u3000]+[，。！？；」』》）…]*")
PROSE = re.compile(r"賦|誄|胠篋")  # 賦、誄與駢散文：依段落排，只在標點處換行


# 一頁收多首的篇目：下列句子開始另一首，之前空一行
NEXT_POEM = {
    "西江月·嘲賈寶玉二首": ("富貴不知樂業",),
    "題帕三絕句": ("其二", "其三"),
    "詠白海棠·湘雲二首": ("蘅芷階通",),
    "和尚贊通靈玉二首": ("粉漬脂痕",),
}


# 聯句：每行以「人名：」開頭，篇頁在句前用小字標出
LIANJU = ("蘆雪廣即景聯句", "中秋夜大觀園即景聯句三十五韻")


def longest(text):
    """最長一句（含標點）的字數，供樣式表在窄螢幕縮小字號；介於 8 與 14 之間。"""
    return max(8, min(14, max((len(c) for c in CLAUSE.findall(text)), default=8)))


def verse_html(it):
    """篇頁正文：詩詞曲聯每句一行；夾敘夾議的行與賦、誄依原段落。"""
    if it["title"] in LIANJU:
        ps, last = [], None
        for line in it["text"].split("\n"):
            who, verse = line.split("：", 1)
            for x in CLAUSE.findall(verse):
                label, last = (who if who != last else ""), who
                ps.append(f'<p><span class="who">{label}</span>{html.escape(x)}</p>')
        n = longest("\n".join(it["text"].split("："))) + 3
        return f'<div class="verse lian" style="--n:{n}">' + "".join(ps) + "</div>"
    out = []
    for line in it["text"].split("\n"):
        if PROSE.search(it["title"]) or re.search("道|「", line):
            out.append(line)
        else:
            out.extend(c.strip() for c in CLAUSE.findall(line) if c.strip())
    n = longest("\n".join(out))
    starts, ps, found = NEXT_POEM.get(it["title"], ()), [], 0
    for x in out:
        gap = x.startswith(starts) if starts else False
        found += gap
        ps.append(f'<p class="gap">{html.escape(x)}</p>' if gap else f"<p>{html.escape(x)}</p>")
    assert found == len(starts), ("分首位置不符", it["title"], found)
    return f'<div class="verse" style="--n:{n}">' + "".join(ps) + "</div>"


def mark_verse(items):
    """凡例與各回原文中的詩詞段落：加上 verse 類別，窄螢幕只在句末換行。"""
    for n in sorted({it["chapter"] for it in items}):
        path = ROOT / (f"chapters/{n:02d}.html" if n else "fanli.html")
        own = [it for it in items if it["chapter"] == n]
        body = [shici.norm(it["text"])[0] for it in own if not it["author"].startswith("批書人")]
        note = [shici.norm(it["text"])[0] for it in own if it["author"].startswith("批書人")]

        later = tuple(x for it in own for x in NEXT_POEM.get(it["title"], ()) if not x.startswith("其"))

        def mark(m):
            tag, attrs, inner, close = m.groups()
            p = shici.Body()
            p.feed(f"<article>{m.group(0)}</article>")
            p.close()
            text, pool = "\n".join(p.paras), body
            if not text.strip(" \u3000"):
                text, pool = "\n".join(p.notes), note
            key = shici.norm(text)[0]
            clauses = CLAUSE.findall(text)
            if (len(key) < 8 or re.search("道：|道「", text) or max(map(len, clauses)) > 14
                    or not any(key in t for t in pool)):
                return m.group(0)
            # 段首空格在手機上隱藏，免得單獨佔一行
            inner = re.sub(r"^((?:<[^>]+>)*)([ \u3000]+)", r'\1<span class="ind">\2</span>', inner)
            cls = "verse gap" if later and text.strip(" \u3000").startswith(later) else "verse"
            if 'class="' in attrs:
                attrs = attrs.replace('class="', f'class="{cls} ')
            else:
                attrs += f' class="{cls}"'
            return f'<{tag}{attrs} style="--n:{longest(text)}">{inner}{close}'

        page_html = path.read_text(encoding="utf-8")
        # 維基文庫的 <poem> 內可能又有 <p>，段落到下一個 <p> 之前為止
        page_html = re.sub(r'<(p(?=[ >])|div(?= class="center"))([^>]*)>((?:(?!<p[ >]).)*?)(</(?:p|div)>|(?=<p[ >]))',
                           mark, page_html, flags=re.S)
        path.write_text(page_html, encoding="utf-8")


def build_shici(chapters):
    """詩詞聯賦目錄（shici.html）及各篇頁面（shici/）。"""
    items = shici.load(ROOT)
    mark_verse(items)
    titles = {i: t for i, _, t in chapters}
    out = ROOT / "shici"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.html"):
        old.unlink()

    def src(n):
        return f"chapters/{n:02d}.html" if n else "fanli.html"

    def label(n):
        return f"第{cn(n)}回" if n else "凡例"

    def nav(prev, nxt, prefix):
        a = f'<a href="{prev[0]}">← {prev[1]}</a>' if prev else "<span></span>"
        b = f'<a href="{nxt[0]}">{nxt[1]} →</a>' if nxt else "<span></span>"
        return f'<nav class="pager">{a}<span class="mid"><a href="{prefix}shici.html">詩詞聯賦目錄</a></span>{b}</nav>'

    for k, it in enumerate(items):
        n, title = it["chapter"], html.escape(it["title"])
        prev = (f"{k:03d}.html", "上一篇") if k else None
        nxt = (f"{k+2:03d}.html", "下一篇") if k + 1 < len(items) else None
        lines = verse_html(it)
        body = (f'<article class="text shici"><h1>{title}</h1>'
                f'<dl class="meta"><dt>作者</dt><dd>{html.escape(it["author"])}</dd>'
                f'<dt>出處</dt><dd><a href="../{src(n)}">{label(n)}{"　" + titles[n] if n else ""}</a></dd></dl>'
                f'{lines}</article>{nav(prev, nxt, "../")}')
        (out / f"{k+1:03d}.html").write_text(
            page(f"{title}｜詩詞聯賦｜脂硯齋重評石頭記", body, prefix="../", with_toggles=False,
                 topnav=nav(prev, nxt, "../"), desc=f"{it['title']}　{it['author']}　{label(n)}"),
            encoding="utf-8")

    groups = {}
    for k, it in enumerate(items):
        groups.setdefault(it["chapter"], []).append(
            f'<li><a href="shici/{k+1:03d}.html">{html.escape(it["title"])}</a></li>')
    index = "".join(
        f'<h2><a href="{src(n)}">{label(n)}</a></h2><ul>{"".join(li)}</ul>'
        for n, li in groups.items())
    top = ('<nav class="pager"><a href="index.html">← 首頁</a><span class="mid">'
           '<a href="index.html" class="toc-open">目錄 ▾</a></span><span></span></nav>')
    body = f'<article class="text shici-index"><h1>詩詞聯賦</h1>{index}</article>'
    (ROOT / "shici.html").write_text(
        page("詩詞聯賦｜脂硯齋重評石頭記", body, with_toggles=False, topnav=top,
             desc="脂硯齋重評石頭記 詩詞聯賦目錄"), encoding="utf-8")


def build_wiki(name, heading, article, kept, note, desc):
    """內容由 scripts/about.py 從維基百科截取的介紹頁（source/<name> → <name>）。"""
    src = (SRC / name).read_text(encoding="utf-8")
    rev = re.match(r"<!-- revision (\d+) -->\n", src)
    content = src[rev.end():]
    heads = []

    def anchor(m):
        heads.append((m.group(1), m.group(2)))
        return f'<h{m.group(1)} id="s{len(heads)}">{m.group(2)}</h{m.group(1)}>'

    content = re.sub(r"<h([234])>(.*?)</h\1>", anchor, content)
    index = "".join(f'<li class="lv{lv}"><a href="#s{i}">{t}</a></li>' for i, (lv, t) in enumerate(heads, 1))
    intro, sep, rest = content.partition("<h2 ")  # 章節目錄放在導言之後
    top = ('<nav class="pager"><a href="index.html">← 首頁</a><span class="mid">'
           '<a href="index.html" class="toc-open">目錄 ▾</a></span><span></span></nav>')
    body = (f'<article class="text about"><h1>{heading}</h1>'
            f'{intro}<nav class="about-toc" aria-label="本頁章節"><ul>{index}</ul></nav>{sep}{rest}</article>')
    # 本頁除所據之維基百科條目外不加任何外鏈，故另用頁尾
    foot = (f'<p>本頁內容取自<a href="https://zh.wikipedia.org/wiki/{article[1]}">維基百科「{article[0]}」條目</a>'
            f'（修訂版本 {rev.group(1)}），依創用 CC「姓名標示－相同方式分享 4.0」（CC BY-SA 4.0）授權使用。</p>\n'
            f'<p>改動：只收導言及{kept}各節；{note}以繁體字顯示；刪去圖片、資訊框、腳註、維護提示及原有連結。</p>\n'
            '<p>「怡紅快綠」背景圖及閒章由站長指引 ChatGPT 生成。題圖取自維基文庫，字為胡適所題。</p>')
    (ROOT / name).write_text(
        page(f"{heading}｜脂硯齋重評石頭記", body, with_toggles=False, topnav=top, foot=foot, desc=desc),
        encoding="utf-8")


def build_about():
    build_wiki("about.html", "關於《紅樓夢》", ("紅樓夢", "%E7%BA%A2%E6%A5%BC%E6%A2%A6"), "「作者」至「版本」", "",
               "關於《紅樓夢》：作者、主題思想、成書過程、故事情節、人物、藝術特點與版本")
    build_wiki("caoxueqin.html", "曹雪芹", ("曹雪芹", "%E6%9B%B9%E9%9B%AA%E8%8A%B9"), "「家世」至「遺物」",
               "「《紅樓夢》」一節改為本站頁面連結；原文「洩對世道的不滿」改作「發洩對世道的不滿」；", "曹雪芹：家世、名號、生平、文學、工藝與手藝、繪畫、思想個性與遺物")


def main():
    chapters = []
    # 序
    wt, _ = strip_header(load(1))
    wt = wt.replace("戚序批：", "")
    fns = []
    body = convert(wt, fns, chapter_title="戚蓼生序")
    nav = pager(None, ("fanli.html", "凡例"), "")
    (ROOT / "xu.html").write_text(
        page("戚蓼生序｜脂硯齋重評石頭記", f'<article class="text"><h1>戚蓼生序</h1>{body}</article>{footnote_html(fns)}{nav}', topnav=nav,
             with_toggles=False, desc="戚蓼生序"), encoding="utf-8")

    # 凡例
    wt, _ = strip_header(load(2))
    fns = []
    body = convert(wt, fns)
    nav = pager(("xu.html", "戚蓼生序"), ("chapters/01.html", "第一回"), "")
    (ROOT / "fanli.html").write_text(
        page("凡例｜脂硯齋重評石頭記", f'<article class="text"><h1>凡例</h1>{body}</article>{footnote_html(fns)}{nav}', topnav=nav,
             desc="脂硯齋重評石頭記 凡例"), encoding="utf-8")

    # 回目以目錄頁為準
    TOC = {}
    for m in re.finditer(r"\[\[/第(\S+?)回\|[^\]]*\]\][\s　]*(\S+[\s　]+\S+)", load(0)):
        TOC[[cn(k) for k in range(1, 81)].index(m.group(1)) + 1] = re.sub(r"-\{(.*?)\}-", r"\1", re.sub(r"[\s　]+", "　", m.group(2).strip()))

    # 各回
    (ROOT / "chapters").mkdir(exist_ok=True)
    for i in range(1, 81):
        wt, section = strip_header(load(i + 2))
        hui = f"第{cn(i)}回"
        title = TOC.get(i) or re.sub(r"^第\S+回[\s　]*", "", section).strip()
        chapters.append((i, hui, title))
        fns = []
        body = convert(wt, fns, chapter_title=hui)
        prev = ("../fanli.html", "凡例") if i == 1 else (f"{i-1:02d}.html", f"第{cn(i-1)}回")
        nxt = (f"{i+1:02d}.html", f"第{cn(i+1)}回") if i < 80 else ("../appendix/81.html", "附錄　第八十一回")
        h = f'<h1><span class="hui">{hui}</span><span class="ht">{couplet(title)}</span></h1>'
        html_ = page(f"{hui}　{title}｜脂硯齋重評石頭記",
                     f'<article class="text">{h}{body}</article>{footnote_html(fns)}{pager(prev, nxt, "../")}',
                     prefix="../", topnav=pager(prev, nxt, "../"), desc=f"脂硯齋重評石頭記 {hui} {title}")
        (ROOT / "chapters" / f"{i:02d}.html").write_text(html_, encoding="utf-8")

    # 附錄：程甲本後四十回（維基文庫《紅樓夢》匯校本，後四十回以程甲本為底本）
    (ROOT / "appendix").mkdir(exist_ok=True)
    appx = []
    for i in range(81, 121):
        wt = load_path(SRC / "cheng" / f"{i:03d}.json")
        title = ""
        m = re.search(r"\{\{center\|'''(第\S+回)[\s　]*(.*?)'''\}\}", wt)
        if m:
            title = m.group(2).strip()
            wt = wt[: m.start()] + wt[m.end():]
        wt = "\n".join(l for l in wt.split("\n") if "[[" not in l and l.strip() != "----")
        wt = re.sub(r"\{\{(清朝作品|样式:[^}]*|Textquality[^}]*)\}\}", "", wt)
        wt = wt.translate(str.maketrans({"“": "「", "”": "」", "‘": "『", "’": "』"}))  # 引號統一為直排式
        hui = f"第{cn(i)}回"
        appx.append((i, hui, title))
        fns = []
        body = convert(wt, fns)
        prev = ("../chapters/80.html", "第八十回") if i == 81 else (f"{i-1}.html", f"第{cn(i-1)}回")
        nxt = (f"{i+1}.html", f"第{cn(i+1)}回") if i < 120 else None
        h = f'<p class="appx-tag">附錄　程甲本後四十回</p><h1><span class="hui">{hui}</span><span class="ht">{couplet(title)}</span></h1>'
        (ROOT / "appendix" / f"{i}.html").write_text(
            page(f"{hui}　{title}｜附錄｜脂硯齋重評石頭記",
                 f'<article class="text">{h}{body}</article>{footnote_html(fns)}{pager(prev, nxt, "../")}',
                 prefix="../", with_toggles=False, topnav=pager(prev, nxt, "../"), desc=f"紅樓夢 程甲本 {hui} {title}"),
            encoding="utf-8")
    appx_toc = "".join(
        f'<li><a href="appendix/{i}.html"><span class="hui">{hui}</span><span class="ht">{couplet(t)}</span></a></li>'
        for i, hui, t in appx
    )

    build_shici(chapters)
    build_about()

    # 目錄彈窗資料
    # 附加頁面（非正文），與序、凡例、各回分開排列
    extras = [["shici.html", "詩詞聯賦"], ["about.html", "關於《紅樓夢》"], ["caoxueqin.html", "曹雪芹"]]
    toc_data = [["index.html", "首頁", ""], ["extras", extras], ["xu.html", "戚蓼生序", ""], ["fanli.html", "凡例", ""]]
    toc_data += [[f"chapters/{i:02d}.html", hui, t] for i, hui, t in chapters]
    toc_data += [["appendix", "附錄　程甲本後四十回", ""]]
    toc_data += [[f"appendix/{i}.html", hui, t] for i, hui, t in appx]
    (ROOT / "js" / "toc.js").write_text(
        "// 由 scripts/build.py 生成\nwindow.TOC = " + json.dumps(toc_data, ensure_ascii=False) + ";\n",
        encoding="utf-8")

    # 目錄
    legend = "".join(
        f'<li><span class="sw ed-{k}"></span>{name}</li>' for k, name, _ in EDITIONS
    )
    toc = "".join(
        f'<li><a href="chapters/{i:02d}.html"><span class="hui">{hui}</span><span class="ht">{couplet(t)}</span></a></li>'
        for i, hui, t in chapters
    )
    extra_links = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in extras)
    body = f"""<section class="intro">
<h1><img class="title-img" src="img/title.svg" alt="脂硯齋重評石頭記"></h1>
<p class="byline">曹雪芹　著　·　脂硯齋　評</p>
<p>本站匯集《脂硯齋重評石頭記》庚辰本、己卯本、甲戌本之正文與脂批，並收蒙府、戚序等本批語。三本所缺之第六十四、六十七回及第二十二回未完部分，以其他脂本配補。文本據維基文庫整理。</p>
<p>正文以黑色顯示；各本批語以不同顏色區分，可於每頁上方開關。批語前以方頭括號標明位置：【眉】眉批、【側】側批、【夾】雙行夾批、【回前】回前總批、【回末】回末總批、【批】位置未詳。</p>
<ul class="legend">{legend}</ul>
</section>
<nav class="extras" aria-label="附加頁面"><ul>{extra_links}</ul></nav>
<nav class="toc">
<ol class="chapters"><li><a href="xu.html"><span class="hui">戚蓼生序</span></a></li><li><a href="fanli.html"><span class="hui">凡例</span></a></li>{toc}</ol>
<h2 class="appx-h">附錄　程甲本後四十回</h2>
<p class="appx-note">後四十回無脂批。文本據維基文庫《紅樓夢》匯校本（後四十回以程甲本為底本）。</p>
<ol class="chapters">{appx_toc}</ol>
</nav>"""
    (ROOT / "index.html").write_text(
        page("脂硯齋重評石頭記", body, with_toggles=False, logo=False,
             desc="《脂硯齋重評石頭記》八十回正文及甲戌、己卯、庚辰、蒙府、戚序諸本脂批，分色顯示，可開關。"),
        encoding="utf-8")

    print(json.dumps(STATS, ensure_ascii=False), file=sys.stderr)
    print("unlabelled samples:", UNLABELLED_SAMPLES, file=sys.stderr)


if __name__ == "__main__":
    main()
