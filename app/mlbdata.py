"""📊 Số liệu MLB thật cho video kiểu "giải thích số liệu / mô phỏng".

Nguồn (tải về máy, lưu ở library/mlb/, tự làm mới mỗi tuần):
- Baseball-Reference: war_daily_bat.txt, war_daily_pitch.txt – WAR của mọi cầu thủ theo từng mùa (1871 → nay).
- MLB Stats API (statsapi.mlb.com): quốc tịch (nơi sinh), vị trí chính, vị trí từng mùa, thành tích đội.

Dùng để: lập đội "chỉ cầu thủ nước X" (1 mùa hoặc mỗi người ở mùa đỉnh cao), tính WAR của vài cầu thủ trong 1 đội…
Kết quả đưa cho app/mlbsim.py mô phỏng 10.000 mùa.
"""
from __future__ import annotations

import csv
import json
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

BREF = "https://www.baseball-reference.com/data/"
API = "https://statsapi.mlb.com/api/v1/"
UA = {"User-Agent": "Mozilla/5.0 (shorts-maker data fetch)"}
MAX_AGE = 7 * 86400
REPLACEMENT_PCT = 0.294          # đội toàn cầu thủ "thay thế" (WAR 0) thắng khoảng 29,4% (chuẩn Baseball-Reference / FanGraphs)
SHORT_SEASONS = {2020: 60, 1981: 107, 1994: 114, 1995: 144}   # mùa bị rút ngắn → quy WAR về 162 trận
HIT_POS = ("C", "1B", "2B", "3B", "SS", "LF", "CF", "RF", "DH")
POS_JA = {"C": "キャッチャー", "1B": "ファースト", "2B": "セカンド", "3B": "サード", "SS": "ショート", "LF": "レフト",
          "CF": "センター", "RF": "ライト", "DH": "DH", "SP": "先発", "RP": "救援"}
_lock = threading.Lock()


def _dir() -> Path:
    from .config import LIBRARY
    d = LIBRARY / "mlb"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _get(url: str, timeout: int = 90) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _api(path: str, **params) -> dict:
    q = urllib.parse.urlencode(params)
    return json.loads(_get(API + path + ("?" + q if q else ""), 60))


def war_file(kind: str, log=print, force: bool = False) -> Path:
    """Tải (nếu chưa có / quá 7 ngày) file WAR của Baseball-Reference: kind = bat | pitch."""
    f = _dir() / f"war_daily_{kind}.txt"
    if force or not f.exists() or time.time() - f.stat().st_mtime > MAX_AGE:
        log(f"    📊 Tải số liệu WAR ({'đánh' if kind == 'bat' else 'ném'}) từ Baseball-Reference...")
        try:
            data = _get(BREF + f"war_daily_{kind}.txt", 180)
            if b"WAR" not in data[:3000]:
                raise RuntimeError("file không đúng định dạng")
            f.write_bytes(data)
        except Exception as e:  # noqa: BLE001 – đã có file cũ thì dùng tạm
            if not f.exists():
                raise RuntimeError(f"Không tải được số liệu WAR từ Baseball-Reference ({str(e)[:120]})") from e
            log(f"    ⚠️ Chưa làm mới được số liệu WAR ({str(e)[:80]}) → dùng bản đã tải")
    return f


def _f(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


_cache: dict = {}


def seasons(log=print) -> dict:
    """{(mlb_id, năm): {...}} – cộng các lần chuyển đội trong mùa. war = WAR đánh + WAR ném (cầu thủ 2 vai như Ohtani cộng cả hai)."""
    key = tuple(int(war_file(k, log).stat().st_mtime) for k in ("bat", "pitch"))
    if _cache.get("key") == key:
        return _cache["data"]
    out: dict = {}

    def row(r):
        mid, y = r.get("mlb_ID") or "", r.get("year_ID") or ""
        if not mid or mid == "NULL" or not y.isdigit() or r.get("lg_ID") not in ("AL", "NL"):
            return None
        e = out.setdefault((mid, int(y)), {"id": mid, "year": int(y), "name": r.get("name_common") or "", "teams": [],
                                           "bat": 0.0, "pitch": 0.0, "PA": 0, "G": 0, "GS": 0, "IPouts": 0, "pitcher": False})
        if r.get("team_ID") and r["team_ID"] not in e["teams"]:
            e["teams"].append(r["team_ID"])
        return e
    with open(_dir() / "war_daily_bat.txt", encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            e = row(r)
            if e is not None:
                e["bat"] += _f(r.get("WAR"))
                e["PA"] += int(_f(r.get("PA")))
    with open(_dir() / "war_daily_pitch.txt", encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            e = row(r)
            if e is not None:
                e["pitch"] += _f(r.get("WAR"))
                e["G"] += int(_f(r.get("G")))
                e["GS"] += int(_f(r.get("GS")))
                e["IPouts"] += int(_f(r.get("IPouts")))
                e["pitcher"] = True
    for e in out.values():
        e["war"] = round(e["bat"] + e["pitch"], 2)
        k = 162 / SHORT_SEASONS.get(e["year"], 162)
        e["war162"] = round(e["war"] * k, 2)          # mùa ngắn (2020: 60 trận) → quy về 162 trận
    _cache.update(key=key, data=out)
    return out


def _people_file() -> Path:
    return _dir() / "people.json"


def people(ids: list[str], log=print) -> dict:
    """{mlb_id: {"name", "country", "pos"}} – hỏi MLB Stats API 300 người / lần, lưu lại (quốc tịch không đổi)."""
    with _lock:
        try:
            db = json.loads(_people_file().read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            db = {}
        miss = [i for i in dict.fromkeys(ids) if i not in db]
        if miss:
            log(f"    📊 Tra quốc tịch / vị trí {len(miss)} cầu thủ từ MLB Stats API...")
        for k in range(0, len(miss), 300):
            part = miss[k:k + 300]
            d = _api("people", personIds=",".join(part), fields="people,id,fullName,birthCountry,primaryPosition,abbreviation")
            for pp in d.get("people") or []:
                db[str(pp["id"])] = {"name": pp.get("fullName") or "", "country": pp.get("birthCountry") or "",
                                     "pos": (pp.get("primaryPosition") or {}).get("abbreviation") or ""}
            for i in part:
                db.setdefault(i, {"name": "", "country": "", "pos": ""})
            _people_file().write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return {i: db[i] for i in ids if i in db}


def by_country(country: str, since: int = 1964, log=print) -> list[dict]:
    """Mọi mùa giải của cầu thủ sinh ở nước đó (country theo MLB: "Japan", "South Korea", "Dominican Republic"…)."""
    ss = seasons(log)
    ids = sorted({mid for (mid, y) in ss if y >= since})
    pe = people(ids, log)
    return [dict(e, country=pe[e["id"]]["country"], pos=pe[e["id"]]["pos"]) for (mid, y), e in ss.items()
            if y >= since and pe.get(mid, {}).get("country") == country]


def fielding(mid: str, year: int) -> dict:
    """Số trận ở từng vị trí trong mùa đó {"RF": 150, "DH": 4} (MLB Stats API, lưu lại)."""
    f = _dir() / "fielding.json"
    with _lock:
        try:
            db = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            db = {}
    if mid not in db:
        d = _api(f"people/{mid}/stats", stats="yearByYear", group="fielding")
        by: dict = {}
        for s in ((d.get("stats") or [{}])[0].get("splits") or []):
            pos = (s.get("position") or {}).get("abbreviation") or ""
            if pos:
                yy = by.setdefault(str(s.get("season")), {})
                yy[pos] = yy.get(pos, 0) + int(s.get("stat", {}).get("gamesPlayed") or 0)
        with _lock:
            try:
                db = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                db = {}
            db[mid] = by
            f.write_text(json.dumps(db), encoding="utf-8")
    return db[mid].get(str(year), {})


def team_record(team: str, year: int) -> dict:
    """Thành tích thật của 1 đội (tên tiếng Anh, VD "Dodgers") trong mùa: {"name", "wins", "losses"}."""
    d = _api("standings", leagueId="103,104", season=year)
    for r in d.get("records") or []:
        for t in r.get("teamRecords") or []:
            if team.lower() in t["team"]["name"].lower():
                return {"name": t["team"]["name"], "wins": t["wins"], "losses": t["losses"]}
    raise RuntimeError(f"Không thấy đội {team} mùa {year}")


def peak_seasons(cands: list[dict]) -> list[dict]:
    """Mỗi cầu thủ 1 mùa đỉnh cao (WAR thật cao nhất – không chọn theo WAR quy đổi để mùa 60 trận 2020 không bị phóng đại)."""
    best: dict = {}
    for c in cands:
        if c["id"] not in best or c["war"] > best[c["id"]]["war"]:
            best[c["id"]] = c
    return sorted(best.values(), key=lambda c: -c["war"])


def build_team(cands: list[dict], pos_of=None, sp_n: int = 5, rp_n: int = 7, one_per_player: bool = True) -> dict:
    """Xếp đội hình mạnh nhất từ danh sách mùa giải (mỗi người 1 lần): 9 vị trí đánh + 5 ném chính + 7 ném phụ.
    pos_of(cand) → {vị trí: số trận}; vị trí trống = cầu thủ mức "thay thế" (WAR 0). Trả về {"lineup", "sp", "rp", "war", "empty"}."""
    pos_of = pos_of or (lambda c: {c.get("pos") or "": 1})
    used: set = set()
    best = sorted(cands, key=lambda c: -c["war"])
    lineup: dict = {}
    hitters = [c for c in best if c["bat"] > 0.3 and c["PA"] >= 150]
    for c in hitters:                                   # ưu tiên người WAR cao vào vị trí họ đã chơi nhiều nhất
        if one_per_player and c["id"] in used:
            continue
        ps = pos_of(c)
        for pos, cnt in sorted(ps.items(), key=lambda kv: -kv[1]):
            slot = pos if pos in HIT_POS else ("CF" if pos == "OF" else None)
            if slot and slot != "DH" and slot not in lineup and (cnt >= 10 or len(ps) == 1):
                lineup[slot] = dict(c, slot=slot, use="bat")
                used.add(c["id"])
                break
    for c in hitters:                                   # DH: người đánh tốt nhất còn lại
        if "DH" in lineup:
            break
        if not (one_per_player and c["id"] in used):
            lineup["DH"] = dict(c, slot="DH", use="bat")
            used.add(c["id"])
    pit = sorted((c for c in cands if c["pitcher"] and c["IPouts"] >= 60), key=lambda c: -c["pitch"])
    sp, rp = [], []
    for c in pit:
        if one_per_player and c["id"] in used and not any(x["id"] == c["id"] and x.get("use") == "bat" for x in lineup.values()):
            continue
        starter = c["GS"] >= max(8, c["G"] * 0.5)
        if starter and len(sp) < sp_n and c["id"] not in {x["id"] for x in sp}:
            sp.append(dict(c, slot="SP", use="pitch"))
            used.add(c["id"])
        elif not starter and len(rp) < rp_n and c["id"] not in {x["id"] for x in rp + sp}:
            rp.append(dict(c, slot="RP", use="pitch"))
            used.add(c["id"])
    # WAR của đội: người đánh tính WAR đánh (+ WAR ném nếu cũng nằm trong nhóm ném, VD Ohtani), người ném tính WAR ném
    k = lambda c: 162 / SHORT_SEASONS.get(c["year"], 162)   # noqa: E731
    war = sum(c["bat"] * k(c) for c in lineup.values()) + sum(c["pitch"] * k(c) for c in sp + rp)
    empty = [p for p in HIT_POS if p not in lineup] + ["SP"] * (sp_n - len(sp)) + ["RP"] * (rp_n - len(rp))
    return {"lineup": [lineup[p] for p in HIT_POS if p in lineup], "sp": sp, "rp": rp, "war": round(war, 1), "empty": empty}


def expected_wins(team_war: float, games: int = 162) -> float:
    """Số trận thắng dự kiến = đội mức "thay thế" (~47,6 trận / 162) + tổng WAR."""
    return REPLACEMENT_PCT * games + team_war * games / 162
