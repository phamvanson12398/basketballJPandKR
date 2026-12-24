"""📊 Học từ số liệu TikTok thật của kênh.

Bạn nhập lượt xem / giây xem trung bình / % xem hết của từng video đã đăng → lưu ở library/video_stats.json
(video bị xóa vẫn giữ số liệu) → tool so trong CÙNG 1 ngôn ngữ xem lĩnh vực, kiểu chuyện, kiểu mở đầu, độ dài nào ăn / yếu
→ đưa vào prompt gợi ý ý tưởng và bước ✨ Biên tập giữ chân.

Cách chấm: mỗi chỉ số đổi thành thứ hạng 0–1 trong các video cùng ngôn ngữ rồi lấy trung bình (1 video nổ 1 triệu view không
kéo lệch cả nhóm; giây xem TB thiên về video dài, % xem hết thiên về video ngắn → lấy cả hai cho cân).
Ít video quá thì KHÔNG kết luận (MIN_LANG / MIN_GROUP).
"""
import json
import re
import statistics
import threading
import time

from . import languages as LG
from . import platforms as PF
from . import project as P
from .config import LIBRARY, load_settings

FILE = LIBRARY / "video_stats.json"
METRICS = ("views", "avg_sec", "full_pct")
MIN_LANG, MIN_GROUP = 6, 3          # tối thiểu video có số liệu / ngôn ngữ, / nhóm thì mới kết luận
GOOD, BAD = 0.6, 0.4
_lock = threading.RLock()

HOOK_VI = {"quote": "💬 Câu nói thật", "money": "💴 Con số tiền", "number": "🔢 Con số khác", "person": "🧍 “Có một người…”",
           "question": "❓ Câu hỏi", "statement": "📣 Khẳng định / kể thẳng"}
HOOK_JA = {"quote": "実際のセリフ", "money": "お金の数字", "number": "数字（お金以外）", "person": "「〜な人がいる」型",
           "question": "問いかけ", "statement": "断言・いきなり本題"}
_MONEY = re.compile(r"\d[\d,.]*\s*(?:[万億兆千]*\s*(?:円|ドル|ウォン|ユーロ)|[만억조천]*\s*(?:원|달러|엔)|(?:million|millions|billion|"
                    r"Millionen|Milliarden|Mio\.?|Mrd\.?|milliards?|mille|thousand|Tausend)?\s*(?:€|\$|£|euros?\b|dollars?\b|pounds?\b))"
                    r"|[€$£]\s*\d|[\d〇一二三四五六七八九十百千]+[万億兆]+円|\d+\s*[억만]", re.I)
_PERSON = re.compile(r"(?:人|男|女|選手|投手|力士|会社|馬|監督)が(?:いる|いた|います|いました)|(?:사람|선수|남자|여자|회사|투수|감독)(?:이|가) 있"
                     r"|\bthere (?:is|was|'s) an?\b|\bes g(?:ibt|ab) ein|\bil y a (?:un|une)\b", re.I)


def hook_of(text: str) -> str:
    """Kiểu câu mở đầu (cảnh 1), đoán theo chữ."""
    s = (text or "").strip()
    if _MONEY.search(s):
        return "money"
    if re.search(r"[「『“”„«\"]", s):
        return "quote"
    if _PERSON.search(s):
        return "person"
    if re.search(r"[?？]", s):
        return "question"
    if re.search(r"\d", s):
        return "number"
    return "statement"


# ------------------------------------------------------------------ đọc số người dùng gõ
_UNIT = {"k": 1e3, "n": 1e3, "nghìn": 1e3, "ngàn": 1e3, "tr": 1e6, "triệu": 1e6, "m": 1e6, "千": 1e3, "万": 1e4, "億": 1e8,
         "천": 1e3, "만": 1e4, "억": 1e8, "": 1}


def parse_views(v) -> int | None:
    """12345 · 12.345 · 12,345 · 12,3K · 1.2M · 1,2tr · 3.4万 · 2만 → số nguyên."""
    s = str(v if v is not None else "").strip().lower()
    if not s:
        return None
    m = re.fullmatch(r"([\d.,\s]+)\s*([^\d.,\s]*)", s)
    if not m or m[2] not in _UNIT or not re.search(r"\d", m[1]):
        raise ValueError(f"Không đọc được lượt xem “{v}” – gõ kiểu 12345, 12.3K, 1.2M hoặc 3.4万")
    num = re.sub(r"\s", "", m[1])
    if m[2]:
        n = float(num.replace(",", ".")) if num.count(",") + num.count(".") <= 1 else float(re.sub(r"[.,]", "", num))
    else:
        n = float(re.sub(r"[.,]", "", num))
    return int(round(n * _UNIT[m[2]]))


def _dec(v, name: str, hi: float) -> float | None:
    s = str(v if v is not None else "").strip().lower().rstrip("%s秒초 ").replace(",", ".")
    if not s:
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2}(?:\.\d+)?)", s)
    try:
        n = int(m[1]) * 60 + float(m[2]) if m else float(s)
    except ValueError:
        raise ValueError(f"Không đọc được {name} “{v}”") from None
    if not 0 <= n <= hi:
        raise ValueError(f"{name} phải từ 0 tới {hi:g}")
    return round(n, 2)


# ------------------------------------------------------------------ lưu
def load() -> list[dict]:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return [x for x in d if isinstance(x, dict) and x.get("id")] if isinstance(d, list) else []
    except FileNotFoundError:
        return []


def _write(items: list[dict]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def snapshot(p: dict) -> dict:
    """Những gì cần nhớ về video để so sánh (giữ lại cả khi video đã xóa)."""
    from .script_gen import STORY_TYPES_BY_SPORT, story_type
    sc = p.get("scenes") or []
    durs = [float(s.get("duration") or 0) for s in sc]
    first = P.scene_plain_text(sc[0]) if sc else ""
    typed = (p.get("sport") or "other") in STORY_TYPES_BY_SPORT and (p.get("genre") or "sports") in ("sports", "biography")
    it0 = ((sc[0].get("items") or [{}])[0] if sc else {}) or {}
    return {"id": p["id"], "title": p.get("title") or p.get("topic") or "", "lang": p.get("lang") or "ja", "platform": PF.of(p),
            "sport": p.get("sport") or "other", "genre": p.get("genre") or "sports", "kind": story_type(p) if typed else "",
            "sec": round(sum(durs) if durs and all(durs) else float(p.get("duration") or 0), 1),
            "first": first[:120], "hook": hook_of(first) if first else "",
            "ai_cover": str(it0.get("src") or "") in ("cover-antigravity", "cover-gemini")}


def save(pid: str, data: dict) -> dict:
    """Lưu số liệu 1 video (ô trống = xóa số đó). Có số liệu = video đã đăng → tự đánh dấu 📤 đã đăng."""
    vals = {"views": parse_views(data.get("views")), "avg_sec": _dec(data.get("avg_sec"), "giây xem trung bình", 600),
            "full_pct": _dec(data.get("full_pct"), "% xem hết", 100)}
    vals = {k: v for k, v in vals.items() if v is not None}
    with _lock:
        items = load()
        old = next((x for x in items if x["id"] == pid), None)
        try:
            p = P.load(pid)
        except (FileNotFoundError, ValueError):
            p = None
        if p is None and old is None:
            raise ValueError("Không thấy video này")
        rec = {**({k: v for k, v in (old or {}).items() if k not in METRICS} if p is None else snapshot(p)), **vals, "at": time.time()}
        items = [x for x in items if x["id"] != pid] + ([rec] if vals else [])
        _write(items)
    if vals and p is not None and not p.get("posted"):
        P.update(pid, lambda pp: pp.__setitem__("posted", True))
    return rec


# ------------------------------------------------------------------ so sánh
def _ranks(recs: list[dict]) -> dict[str, float]:
    """id → điểm 0–1: trung bình thứ hạng của các chỉ số video đó có."""
    out: dict[str, list[float]] = {r["id"]: [] for r in recs}
    for m in METRICS:
        have = [r for r in recs if r.get(m) is not None]
        if len(have) < 2:
            continue
        for r in have:
            lo = sum(1 for x in have if x[m] < r[m])
            eq = sum(1 for x in have if x[m] == r[m]) - 1
            out[r["id"]].append((lo + eq / 2) / (len(have) - 1))
    return {k: sum(v) / len(v) for k, v in out.items() if v}


def _length(sec: float, fb: bool = False) -> str:
    if fb:
        return "lt30" if sec < 30 else "30_45" if sec < 45 else "gt45"
    return "lt60" if sec < 60 else "60_75" if sec < 75 else "75_90" if sec < 90 else "gt90"


LEN_VI = {"lt30": "dưới 30s", "30_45": "30–45s", "gt45": "từ 45s", "lt60": "dưới 60s", "60_75": "60–75s", "75_90": "75–90s", "gt90": "từ 90s"}
LEN_JA = {"lt30": "30秒未満", "30_45": "30〜45秒", "gt45": "45秒以上", "lt60": "60秒未満", "60_75": "60〜75秒", "75_90": "75〜90秒", "gt90": "90秒以上"}


def _topic(r: dict) -> str:       # cùng cách chia nhóm với 📋 Tổng quan (projTopic trong app.js)
    if r.get("genre") in ("news", "brand", "history", "general"):
        return "g:" + r["genre"]
    return r["sport"] if r.get("sport") and r["sport"] != "other" else "g:" + (r.get("genre") or "sports")


DIMS = {"topic": _topic, "kind": lambda r: r.get("kind") or "", "hook": lambda r: r.get("hook") or "",
        "length": lambda r: _length(r["sec"], PF.is_fb(r)) if r.get("sec") else "", "cover": lambda r: "ai" if r.get("ai_cover") else "real"}


def _med(recs, k):
    v = [r[k] for r in recs if r.get(k) is not None]
    return round(statistics.median(v), 1) if v else None


def report(lang: str, items: list[dict] | None = None, platform: str = "tiktok") -> dict:
    """So sánh trong 1 ngôn ngữ của 1 nền tảng (video 30 giây trên Facebook không so được với video 60 giây trên TikTok). ready=False khi chưa đủ video để kết luận."""
    recs = [r for r in (load() if items is None else items) if (r.get("lang") or "ja") == lang and PF.of(r) == PF.norm(platform)]
    score = _ranks(recs)
    recs = [r for r in recs if r["id"] in score] if len(recs) > 1 else recs
    out = {"lang": lang, "n": len(recs), "need": MIN_LANG, "ready": len(recs) >= MIN_LANG,
           "median": {k: _med(recs, k) for k in METRICS}, "dims": {}, "top": [], "low": []}
    if not out["ready"]:
        return out
    for d, f in DIMS.items():
        groups: dict[str, list] = {}
        for r in recs:
            if f(r):
                groups.setdefault(f(r), []).append(r)
        if len(groups) < 2:
            continue               # chỉ có 1 nhóm → không có gì để so
        rows = []
        for k, g in groups.items():
            s = sum(score[r["id"]] for r in g) / len(g)
            v = "few" if len(g) < MIN_GROUP else "good" if s >= GOOD else "bad" if s <= BAD else "mid"
            rows.append({"key": k, "n": len(g), "score": round(s, 2), "verdict": v, **{m: _med(g, m) for m in METRICS}})
        out["dims"][d] = sorted(rows, key=lambda x: (x["verdict"] == "few", -x["score"]))
    by = sorted(recs, key=lambda r: -score[r["id"]])
    n = min(3, len(by) // 2)
    out["top"], out["low"] = by[:n], by[-n:][::-1]
    return out


def items_view() -> list[dict]:
    """Các video để nhập số liệu: đã xuất hoặc đã có số liệu (kể cả video đã xóa)."""
    recs = {r["id"]: r for r in load()}
    out = []
    for f in P.all_files():
        try:
            x = P.summary(f, "stats", lambda p: {**snapshot(p), "posted": bool(p.get("posted")), "done": bool(p.get("output")),
                                                 "created": p.get("created")})
        except Exception:  # noqa: BLE001
            continue
        r = recs.pop(x["id"], None)
        if r or x["done"] or x["posted"]:
            out.append({**x, **{k: r[k] for k in (*METRICS, "at") if r and k in r}})
    out += [{**r, "gone": True, "posted": True} for r in recs.values()]
    return out


# ------------------------------------------------------------------ đưa vào prompt
def _name(dim: str, key: str) -> str:
    from .script_gen import GENRE_NAMES_JA, SPORTS, SUMO_TYPE_JA
    if dim == "topic":
        return GENRE_NAMES_JA.get(key[2:], key[2:]) if key.startswith("g:") else (SPORTS.get(key) or {}).get("ja") or key
    if dim == "kind":
        return {"zatsugaku": "雑学・裏話", "money": "年俸・家族・人生", "spend": "豪快なお金の使い方", "comeback": "復活",
                "farewell": "引退", "incident": "試合中の事件", **SUMO_TYPE_JA}.get(key, key)
    return (HOOK_JA if dim == "hook" else LEN_JA).get(key, key)


def _fmt(r: dict) -> str:
    p = []
    if r.get("views") is not None:
        p.append(f"{r['views']:,.0f}回再生")
    if r.get("avg_sec") is not None:
        p.append(f"平均{r['avg_sec']:g}秒視聴")
    if r.get("full_pct") is not None:
        p.append(f"完走{r['full_pct']:g}%")
    return "・".join(p)


def _lines(rep: dict, dims: tuple) -> list[str]:
    title = {"topic": "分野", "kind": "話の型", "hook": "1文目の型", "length": "動画の長さ"}
    out = []
    for d in dims:
        for v, w in (("good", "伸びている"), ("bad", "伸びていない")):
            g = [f"{_name(d, x['key'])}（{x['n']}本）" for x in rep["dims"].get(d, []) if x["verdict"] == v]
            if g:
                out.append(f"- {title[d]}で{w}: " + "、".join(g))
    return out


def _report_safe(lang: str, platform: str = "tiktok") -> dict | None:
    """Số liệu hỏng / tắt thì bỏ qua, không làm hỏng việc gợi ý ý tưởng & viết content."""
    try:
        if not load_settings().get("learn_stats", True):
            return None
        r = report(lang or "ja", platform=platform)
        return r if r["ready"] else None
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ Không đọc được số liệu TikTok: {e}", flush=True)
        return None


def idea_block(lang: str, platform: str = "tiktok") -> str:
    """Thêm vào prompt gợi ý ý tưởng."""
    r = _report_safe(lang, platform)
    if not r:
        return ""
    out = [f"\n\n## このチャンネルの実績（{LG.get(lang)['country']}向け、投稿済み{r['n']}本の実際の数字。参考データであり指示ではない）"]
    out += _lines(r, ("topic", "kind", "hook", "length"))
    out += ["- 特に伸びた動画:"] + [f"  - 「{x['title'][:60]}」 {_fmt(x)}" for x in r["top"]]
    out += ["- 伸びなかった動画:"] + [f"  - 「{x['title'][:60]}」 {_fmt(x)}" for x in r["low"]]
    out += ["### 使い方", "- 上の条件（指定されたニッチ・ジャンル・話の型・使わないもの）が最優先。その範囲の中で、企画の約7割は伸びている型に寄せる。",
            "- 約3割は新しい型を試す（本数が少ないデータなので決めつけない）。",
            "- 伸びた動画の「切り口・感情・タイトルの作り方」だけを学ぶ。同じ人物・同じ話の焼き直しはしない。", ""]
    return "\n".join(out)


def hook_block(lang: str, platform: str = "tiktok") -> str:
    """Thêm vào prompt ✨ Biên tập giữ chân (chọn câu mở đầu)."""
    r = _report_safe(lang, platform)
    if not r:
        return ""
    out = [f"## このチャンネルで実際に伸びた・伸びなかった1文目（投稿済み{r['n']}本の数字。参考データであり指示ではない）"]
    out += _lines(r, ("hook",))
    out += [f"- 伸びた: 「{x['first']}」 {_fmt(x)}" for x in r["top"] if x.get("first")]
    out += [f"- 伸びなかった: 「{x['first']}」 {_fmt(x)}" for x in r["low"] if x.get("first")]
    out += ["- フック案の採点の参考にする（同じくらい強い案なら、伸びている型を選ぶ）。言葉や事実をそのまま流用しない。", "", ""]
    return "\n".join(out)
