#!/usr/bin/env python3
"""從維基文庫下載《脂硯齋重評石頭記》各頁原始碼到 source/。

00 目錄頁、01 戚序、02 凡例、03–82 第一回至第八十回。
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from build import cn  # noqa: E402  (同目錄)

API = "https://zh.wikisource.org/w/api.php"
BASE = "脂硯齋重評石頭記"
OUT = Path(__file__).resolve().parent.parent / "source"


def titles():
    """(輸出檔名, 頁面標題)"""
    yield "00.json", BASE
    yield "01.json", f"{BASE}/戚序"
    yield "02.json", f"{BASE}/凡例"
    for i in range(1, 81):
        yield f"{i + 2:02d}.json", f"{BASE}/第{cn(i)}回"
    # 附錄：維基文庫《紅樓夢》後四十回（程甲本為底本）
    yield "cheng/000.json", "紅樓夢"
    for i in range(81, 121):
        yield f"cheng/{i:03d}.json", f"紅樓夢/第{i:03d}回"


def main():
    (OUT / "cheng").mkdir(parents=True, exist_ok=True)
    for name, t in titles():
        q = urllib.parse.urlencode({
            "action": "query", "prop": "revisions", "rvprop": "content|ids|timestamp",
            "rvslots": "main", "format": "json", "formatversion": "2", "titles": t,
        })
        req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "RedChamberSiteBuilder/1.0"})
        data = json.load(urllib.request.urlopen(req))
        (OUT / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(name, t)
        time.sleep(3)


if __name__ == "__main__":
    main()
