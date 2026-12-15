"""🌡️ Chấm độ hot cho ý tưởng: chủ đề này đang được nhắc tới cỡ nào, và đã có bao nhiêu kênh làm rồi.

Mỗi ý tưởng (theo nhân vật / chủ đề chính) được đo bằng 3 thứ, không tốn lượt Claude:
  • 📰 Tin 48 giờ qua  – Google News: bao nhiêu bài, bao nhiêu báo khác nhau nhắc tới
  • 📈 Xu hướng tìm kiếm – có nằm trong Google Trends "đang thịnh hành" của nước đó không
  • ▶️ YouTube tuần này – bao nhiêu video mới trong tuần nói về nó (nhiều = đã bão hòa, khó nổi)
→ điểm 0–100 và nhãn: 🔥 đang lên · 🌤️ có tin · ♻️ không có tin mới (nội dung lâu dài) · 🧊 nhiều kênh đã làm · ✨ ít kênh làm.
"""
import re
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from . import hot_news as H

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
GEO = {"ja": "JP", "ko": "KR", "en": "US", "en_gb": "GB", "fr": "FR", "de": "DE"}
CACHE_SEC = 2 * 3600
_cache: dict = {}
_trends: dict = {}
_lock = threading.Lock()


def _get(url: str) -> bytes:
    import requests
    r = requests.get(url, timeout=20, headers=UA)
    r.raise_for_status()
    return r.content


# ---------------------------------------------------------------- 📰 tin 48 giờ qua
def news(subject: str, lang: str, hours: int = 48) -> dict:
    hl, gl, ceid = H.GN.get(lang, H.GN["ja"])
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(f'"{subject}" when:{hours}h')
           + f"&hl={hl}&gl={gl}&ceid={urllib.parse.quote(ceid)}")
    items = H.parse(_get(url), hours)
    return {"items": len(items), "sources": len({x["source"] for x in items}),
            "latest": max((x["ts"] for x in items), default=0), "top": [x["title"] for x in items[:3]]}


# ---------------------------------------------------------------- 📈 Google Trends đang thịnh hành
def trends(lang: str) -> list[str]:
    geo = GEO.get(lang, "JP")
    with _lock:
        c = _trends.get(geo)
        if c and time.time() - c[0] < 1800:
            return c[1]
    words = []
    try:
        root = ET.fromstring(_get(f"https://trends.google.com/trending/rss?geo={geo}"))
        for it in root.iter("item"):
            words.append(it.findtext("title") or "")
            for el in it.iter():
                if el.tag.endswith("news_item_title") and el.text:
                    words.append(el.text)
    except Exception:  # noqa: BLE001
        words = []
    with _lock:
        _trends[geo] = (time.time(), words)
    return words


def in_trends(subject: str, lang: str) -> bool:
    s = H._norm(subject)
    if len(s) < 2:
        return False
    return any(s in H._norm(w) or (len(H._norm(w)) >= 3 and H._norm(w) in s) for w in trends(lang))


# ---------------------------------------------------------------- ▶️ YouTube tuần này
def youtube_week(subject: str) -> dict:
    import yt_dlp
    url = ("https://www.youtube.com/results?search_query=" + urllib.parse.quote(subject)
           + "&sp=EgIIAw%253D%253D")                     # bộ lọc "Tuần này"
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": True, "playlistend": 25}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False) or {}
    key = H._norm(subject)
    hits = [e for e in info.get("entries") or [] if e and key and key in H._norm(e.get("title") or "")]
    return {"videos": len(hits), "views": sum(int(e.get("view_count") or 0) for e in hits)}


# ---------------------------------------------------------------- chấm điểm
def _subject(x: dict) -> str:
    s = str(x.get("subject") or "").strip()
    if s:
        return re.split(r"[（(／/・,、]", s)[0].strip()[:40]
    t = str(x.get("title") or "")
    return re.split(r"[、。！？!?「」『』\s]", t)[0][:20]


def verdict(nw: dict, trend: bool, yt: dict) -> dict:
    heat = min(60, nw.get("sources", 0) * 6 + nw.get("items", 0) * 2) + (30 if trend else 0)
    vids = yt.get("videos", 0)
    score = max(0, min(100, heat + 10 - min(30, vids * 3)))
    tags = []
    if trend or nw.get("sources", 0) >= 5:
        tags.append("🔥 đang lên")
    elif nw.get("items", 0):
        tags.append("🌤️ có tin 2 ngày qua")
    else:
        tags.append("♻️ không có tin mới – nội dung lâu dài")
    if vids >= 8:
        tags.append("🧊 nhiều kênh đã làm tuần này")
    elif vids <= 2 and heat >= 30:
        tags.append("✨ ít kênh làm – nên làm ngay")
    return {"score": score, "tags": tags}


def score_one(x: dict, lang: str) -> dict:
    subj = _subject(x)
    key = (lang, subj)
    with _lock:
        c = _cache.get(key)
        if c and time.time() - c[0] < CACHE_SEC:
            return dict(c[1], cached=True)
    out = {"subject": subj}
    if not subj:
        return dict(out, error="không rõ nhân vật / chủ đề")
    errs = []
    try:
        nw = news(subj, lang)
    except Exception as e:  # noqa: BLE001
        nw, _ = {"items": 0, "sources": 0}, errs.append(f"tin: {str(e)[:60]}")
    tr = in_trends(subj, lang)
    try:
        yt = youtube_week(subj)
    except Exception as e:  # noqa: BLE001
        yt, _ = {"videos": 0, "views": 0}, errs.append(f"YouTube: {str(e)[:60]}")
    out.update(news=nw, trend=tr, youtube=yt, **verdict(nw, tr, yt))
    if errs:
        out["warn"] = " · ".join(errs)
    if len(errs) < 2:
        with _lock:
            _cache[key] = (time.time(), out)
    return out


def score(items: list[dict], lang: str) -> list[dict]:
    trends(lang)                    # tải trước 1 lần cho cả lượt
    with ThreadPoolExecutor(max_workers=4) as ex:
        return list(ex.map(lambda x: score_one(x, lang), items[:40]))
