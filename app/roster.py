"""👤 Gợi ý ý tưởng bóng chày theo DANH SÁCH CẦU THỦ: lần lượt từng người chưa làm video.

- Lần đầu (và khi gần hết người) tool nhờ AI lập danh sách cầu thủ người xem biết mặt (ngôi sao → cầu thủ fan biết),
  trải từ thập niên 1980 tới nay, lưu ở library/roster.json.
- Mỗi lần gợi ý: bốc những người chưa làm video, lâu chưa được gợi ý nhất → AI chỉ đào chuyện tiền, gia đình, chuyện đời
  của đúng những người đó. Người đã có video thì bỏ hẳn; người AI 2 lần không tìm được chuyện thì tạm bỏ qua.
"""
from __future__ import annotations

import json
import random
import re
import threading
import time

_lock = threading.Lock()
MAX = 1500          # tối đa số người trong 1 danh sách
BATCH = 120         # mỗi lần lập / bổ sung danh sách xin bấy nhiêu người
MISS_MAX = 2        # AI bao nhiêu lần không tìm được chuyện của người đó → tạm bỏ qua

WHO = {
    "ja": "日本人の野球選手・OB・監督（NPB・MLB・高校野球で活躍した／している日本人）",
    "ko": "韓国人の野球選手・OB・監督（KBO・MLBで活躍した／している韓国人）",
    "world": "世界の野球選手・OB（MLBのスター・レジェンド、日本や韓国で活躍した外国人選手も含む）",
}

BUILD_PROMPT = """{who}の名簿を{n}人分作ってください。ショート動画（本人や家族が明かしたお金・家族・人生の話）の主役候補です。

## 条件
- 視聴者（{country}の野球ファン）が名前と顔を知っている人: 大スターだけでなく、ファンなら知っている主力・名脇役・個性派・OB解説者も多めに。
- 1980年代〜現役まで時代をばらけさせる。チーム・ポジション（投手 / 野手）もばらけさせる。
- 実在の人物だけ。同じ人を2回書かない。
{exclude}
## 出力（JSONのみ）
{{"players": [{{"name": "正式なフルネーム（{lang_name}表記）", "team": "主な所属チーム", "era": "主に活躍した年代（例: 1990年代）",
   "known": "有名 / ファンなら知っている"}}]}}
"""

PICK_BLOCK = """
## 👤 今回の主役（最重要・必ず守る）
- 今回の企画の主役は、次の選手だけにする（1人につき1本。リストにない人物は主役にしない）。
- 各選手について、本人・家族が明かした{what}で、まだ動画にしていない話を WebSearch で探す。
  確かな話が見つからない選手は無理に作らず飛ばしてよい（作り話・うろ覚えは禁止）。
- "subject" には下の名前をそのまま書く。
{names}
"""


def scope(lang: str, niche: str) -> str:
    from .extras import baseball_world
    if baseball_world(niche) or lang not in ("ja", "ko"):
        return "world"
    return lang


def _file():
    from .config import ROOT
    return ROOT / "library" / "roster.json"


def _load() -> dict:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save(d: dict) -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _key(lang: str, sc: str) -> str:
    return f"{lang}|{sc}"


def made_people(platform: str) -> list[str]:
    from .extras import told_stories
    return [h["subject"] for h in told_stories(platform) if h.get("made") and h.get("subject")]


def _made(name: str, made: list[str]) -> bool:
    from .extras import _same_person
    return any(_same_person(name, m) for m in made)


def players(lang: str, sc: str) -> list[dict]:
    return (_load().get(_key(lang, sc)) or {}).get("players") or []


def build(lang: str, sc: str, log=print, n: int = BATCH) -> int:
    """Lập / bổ sung danh sách bằng AI. Trả về số người mới thêm."""
    from . import languages as LG
    from .claude_cli import ask, extract_json
    have = players(lang, sc)
    names = [p["name"] for p in have]
    exclude = ("- 次の人はすでに名簿にいるので出さない: " + " / ".join(names)[-3500:] + "\n") if names else ""
    L = LG.get(lang)
    log(f"    👤 Đang {'bổ sung' if have else 'lập'} danh sách cầu thủ ({len(have)} người hiện có)...")
    data = extract_json(ask(BUILD_PROMPT.format(who=WHO[sc], n=n, country=L["country"], lang_name=L["name"], exclude=exclude),
                            timeout=420))
    items = data.get("players") if isinstance(data, dict) else data
    from .extras import _same_person
    new = []
    for x in items if isinstance(items, list) else []:
        nm = re.sub(r"\s+", " ", str((x or {}).get("name") or "")).strip()[:60] if isinstance(x, dict) else ""
        if not nm or any(_same_person(nm, p) for p in names + [y["name"] for y in new]):
            continue
        new.append({"name": nm, "team": str(x.get("team") or "")[:40], "era": str(x.get("era") or "")[:20],
                    "famous": "有名" in str(x.get("known") or "") or "famous" in str(x.get("known") or "").lower()})
    with _lock:
        d = _load()
        e = d.setdefault(_key(lang, sc), {"players": []})
        e["players"] = (e.get("players") or []) + new
        e["players"] = e["players"][:MAX]
        _save(d)
    log(f"    👤 Thêm {len(new)} cầu thủ vào danh sách (tổng {len(have) + len(new)} người)")
    return len(new)


def left(lang: str, sc: str, platform: str) -> list[dict]:
    """Người còn dùng được: chưa có video, chưa bị bỏ qua vì AI nhiều lần không tìm được chuyện."""
    made = made_people(platform)
    return [p for p in players(lang, sc)
            if not _made(p["name"], made) and int((p.get("miss") or {}).get(platform) or 0) < MISS_MAX]


def pick(lang: str, sc: str, platform: str, n: int, log=print, rng: random.Random | None = None,
         exclude: set | None = None) -> list[dict]:
    """Bốc n người chưa làm, lâu chưa được gợi ý nhất (chưa gợi ý bao giờ = trước hết). exclude: người đã giao ở lượt trước."""
    rng = rng or random.Random()
    exclude = exclude or set()

    def left_(): return [p for p in left(lang, sc, platform) if p["name"] not in exclude]
    rest = left_()
    if len(rest) < max(2 * n, 20) and len(players(lang, sc)) < MAX:
        try:
            build(lang, sc, log)
        except Exception as e:  # noqa: BLE001 – không lập được thì dùng người đang có
            log(f"    ⚠️ Chưa bổ sung được danh sách cầu thủ ({str(e)[:120]})")
            if not rest:
                raise
        rest = left_()
    rest.sort(key=lambda p: (float((p.get("asked") or {}).get(platform) or 0), rng.random()))
    return rest[:n]


WHAT = {"salary": "年俸・契約金・ボーナス・賞金などお金の話（金額つき）", "family": "家族（両親・妻・子ども・兄弟）との話",
        "": "お金・家族・人生の話"}


def block(chosen: list[dict], focus: str = "") -> str:
    return PICK_BLOCK.format(what=WHAT.get(focus, WHAT[""]), names="\n".join(f"- {p['name']}" + (f"（{p['team']}）" if p.get("team") else "") for p in chosen))


def record(lang: str, sc: str, platform: str, chosen: list[dict], ideas: list[dict], now: float | None = None) -> dict:
    """Ghi lại: người đã được gợi ý (lần sau bốc người khác), người AI không tìm được chuyện (miss + 1)."""
    from .extras import _same_person
    now = now or time.time()
    subs = [str(x.get("subject") or "") for x in ideas]
    got, miss = [], []
    with _lock:
        d = _load()
        e = d.get(_key(lang, sc)) or {}
        names = {p["name"] for p in chosen}
        for p in e.get("players") or []:
            if p["name"] not in names:
                continue
            p.setdefault("asked", {})[platform] = now
            if any(s and _same_person(p["name"], s) for s in subs):
                p.setdefault("miss", {})[platform] = 0
                got.append(p["name"])
            else:
                p.setdefault("miss", {})[platform] = int((p.get("miss") or {}).get(platform) or 0) + 1
                miss.append(p["name"])
        _save(d)
    return {"got": got, "miss": miss}


def stats(lang: str, sc: str, platform: str) -> dict:
    return {"total": len(players(lang, sc)), "left": len(left(lang, sc, platform))}
