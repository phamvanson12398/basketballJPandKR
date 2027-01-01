"""⏳ Tìm ý tưởng 💴 lương, thưởng, tiền & chuyện đời theo MỐC THỜI GIAN.

Thay vì để AI tự nghĩ (hay quay về vài chuyện nổi tiếng nhất → trùng nhiều), mỗi lần gợi ý tool giao cho AI
1–2 mốc thời gian cụ thể ("chỉ chuyện xảy ra năm 1995〜1999"). Tool nhớ mốc nào đã đào (riêng từng ngách / ngôn ngữ /
nền tảng / kiểu) để lần sau đào mốc khác; mốc đào mãi không ra ý tưởng mới thì nghỉ lâu hơn.
"""
from __future__ import annotations

import datetime as _dt
import json
import random
import re
import threading
import time

_lock = threading.Lock()
DAY = 86400
DRY_REST = 45 * DAY          # mốc không ra ý tưởng mới → mỗi lần như vậy nghỉ thêm 45 ngày


def _file():
    from .config import ROOT
    return ROOT / "library" / "idea_eras.json"


def slots(year: int | None = None) -> list[tuple[str, int, int]]:
    """Các mốc: năm xa gộp 5 năm (ít tư liệu), 2000〜2011 gộp 3 năm, từ 2012 tách từng năm (nhiều chuyện, dễ tìm ảnh)."""
    year = year or _dt.date.today().year
    out = [(f"{a}〜{a + 4}", a, a + 4) for a in range(1980, 2000, 5)]
    out += [(f"{a}〜{a + 2}", a, a + 2) for a in range(2000, 2012, 3)]
    out += [(str(y), y, y) for y in range(2012, year + 1)]
    return out


def key(platform: str, lang: str, focus: str, niche: str) -> str:
    n = re.sub(r"\s+", " ", (niche or "").strip().lower())[:80]
    return f"{platform}|{lang}|{focus or 'money'}|{n}"


def _load() -> dict:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save(d: dict) -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _due(st: dict | None) -> float:
    """Thời điểm mốc được đào lại: chưa đào bao giờ = 0 (ưu tiên nhất)."""
    if not st:
        return 0.0
    return float(st.get("last") or 0) + DRY_REST * int(st.get("dry") or 0)


def pick(k: str, n: int = 2, now: float | None = None, rng: random.Random | None = None) -> list[tuple[str, int, int]]:
    """Chọn n mốc lâu chưa đào nhất (chưa đào = trước hết). n ≥ 2 → 1 mốc trước 2012 + 1 mốc gần đây (trộn xa / gần)."""
    rng = rng or random.Random()
    st = _load().get(k, {})
    allp = slots()
    order = sorted(allp, key=lambda s: (_due(st.get(s[0])), rng.random()))
    if n < 2:
        return order[:1]
    old = [s for s in order if s[1] < 2012]
    new = [s for s in order if s[1] >= 2012]
    got = [x for x in (old[:1] + new[:1])]
    for s in order:                              # n > 2: thêm mốc tiếp theo theo thứ tự ưu tiên
        if len(got) >= n:
            break
        if s not in got:
            got.append(s)
    return sorted(got[:n], key=lambda s: s[1])


def block(chosen: list[tuple[str, int, int]], count: int) -> str:
    """Đoạn dặn AI: mọi ý tưởng phải là chuyện xảy ra trong các mốc đã chọn."""
    names = " と ".join(f"{s[0]}年" for s in chosen)
    per = max(1, round(count / max(1, len(chosen))))
    return f"""
## ⏳ 今回掘る時代（最重要・必ず守る）
- 今回の企画はすべて、{names} に起きた出来事の話にする（契約・年俸・移籍金・ボーナス・賞金・使い道・家族・仕送り・人生の転機など）。
  話の中心になる出来事の年がこの期間に入っていること。人物の現役時代・年齢は問わない（その年に何があったかで選ぶ）。
- 各時代からだいたい {per} 個ずつ。その時代をよく知る人が「懐かしい！」「そんなことあったの？」と思う、あまり動画にされていない話を深く掘る。
  どの時代でも定番の超有名な話ばかりにしない。その年の新聞・雑誌・当時の記事を WebSearch で調べる。
- 各企画の JSON に "year": 出来事の年（西暦の数字、例: 1997）を必ず入れる。
"""


def year_of(x: dict) -> int | None:
    v = x.get("year")
    m = re.search(r"(19[5-9]\d|20\d\d)", str(v if v is not None else ""))
    return int(m.group(1)) if m else None


def record(k: str, chosen: list[tuple[str, int, int]], ideas: list[dict], now: float | None = None) -> dict:
    """Ghi lại đã đào mốc nào, ra mấy ý tưởng mới (sau lọc trùng). Trả về {mốc: số ý tưởng}."""
    now = now or time.time()
    years = [year_of(x) for x in ideas]
    hits = {s[0]: sum(1 for y in years if y is not None and s[1] <= y <= s[2]) for s in chosen}
    known = any(y is not None for y in years)     # AI không ghi năm → không kết luận mốc "cạn"
    with _lock:
        d = _load()
        st = d.setdefault(k, {})
        for s in chosen:
            e = st.setdefault(s[0], {"times": 0, "ideas": 0, "dry": 0})
            e["times"] = int(e.get("times") or 0) + 1
            e["ideas"] = int(e.get("ideas") or 0) + hits[s[0]]
            e["last"] = now
            if known:
                e["dry"] = int(e.get("dry") or 0) + 1 if hits[s[0]] == 0 else 0
        _save(d)
    return hits
