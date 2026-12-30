"""🏟️ Bố cục "Sa bàn chiến thuật": giải thích chiến thuật / vị trí / luật trên sa bàn bóng đá hoặc bóng chày.

Mỗi cảnh có "board" = 1 bước trên sa bàn (cảnh không có board = ảnh / video thật toàn màn hình).
Tọa độ trên board luôn là 0–100:
  ⚽ x: trái → phải, y: 0 = khung thành dưới (đội A phòng ngự), 100 = khung thành trên (đội A tấn công lên trên)
  ⚾ x: trái → phải, y: 0 = sau lưng người bắt bóng, gôn nhà ở (50, 12), sân ngoài ở phía trên
board = {
  "view": "full" | ⚽ "top" "bottom" "center" "box_top" "box_bottom" | ⚾ "infield" "home" "outfield",
  "formation_a": "4-3-3", "formation_b": "4-4-2",              (⚽ xếp sẵn 11 người theo sơ đồ)
  "players": [{"id": "A10", "team": "A", "label": "10", "x": 40, "y": 60}, {"id": "SS", "team": "B", "pos": "SS"}],
  "ball": "A10" | [x, y],
  "moves": [{"type": "pass" | "throw" | "pitch" | "shot" | "hit" | "run" | "dribble" | "press",
             "from"/"who": "A8", "to": "A10" | [x, y] | "GOAL" | "2B", "t": [0.1, 0.5]}],
  "zones": [{"x", "y", "r", "color", "label"} | {"x0", "y0", "x1", "y1", "color", "label"}],
  "lines": [{"y": 70, "label": "オフサイドライン", "color": "yellow"}],
  "focus": ["A10"], "note": "ngắn gọn"
}
Mỗi cảnh dùng tiếp vị trí cuối của cảnh sa bàn trước (các bước nối nhau); "players" chỉ thêm / dời những người được ghi.
"formation_*" hoặc "reset": true → xếp lại từ đầu.
"""
import functools
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONTS, FPS, H, W

TOP, BOT = 300, 1500
MID = (TOP + BOT) / 2
SUB_Y = 1640
GOLD, WHITE = (255, 210, 70), (255, 255, 255)
TEAM = {"A": (225, 45, 55), "B": (40, 110, 230)}
ZCOL = {"red": (235, 60, 60), "blue": (60, 130, 240), "yellow": (255, 210, 70), "green": (70, 210, 120),
        "white": (255, 255, 255), "orange": (255, 150, 50)}
DIAGRAM = {"ja": "図解", "ko": "도해", "de": "Grafik", "fr": "Schéma", "en": "Diagram", "en_gb": "Diagram"}
BALL_MOVES = ("pass", "throw", "pitch", "shot", "hit")
BODY_MOVES = ("run", "dribble", "press")

# ⚽ đơn vị mét (sân 68 × 105) – ⚾ đơn vị tự đặt (gôn nhà (50, 12), mỗi cạnh kim cương ~22.6)
SOCCER_VIEWS = {"full": (34, 52.5, 10.6), "top": (34, 79, 17), "bottom": (34, 26, 17), "center": (34, 52.5, 17),
                "box_top": (34, 92, 30), "box_bottom": (34, 13, 30)}
BASE_VIEWS = {"full": (50, 46, 10.8), "infield": (50, 29, 22), "home": (50, 16, 34), "outfield": (50, 62, 14)}
BASES = {"HOME": (50, 12), "1B": (66, 28), "2B": (50, 44), "3B": (34, 28), "MOUND": (50, 27.6)}
FIELDERS = {"P": (50, 29), "C": (50, 7), "1B": (68, 33), "2B": (60, 45), "SS": (40, 45), "3B": (32, 33),
            "LF": (22, 70), "CF": (50, 82), "RF": (78, 70), "B": (46.5, 12), "R1": (67, 29.5), "R2": (51.5, 45.5),
            "R3": (32.5, 29.5)}
SOCCER_SPOTS = {"GOAL": (50, 100), "OWN_GOAL": (50, 0), "CENTER": (50, 50), "PEN": (50, 89.5), "PEN_B": (50, 10.5)}


# ------------------------------------------------------------------ dữ liệu
def _num(v, lo=-10.0, hi=110.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, f)) if math.isfinite(f) else None


def _pt(v):
    if isinstance(v, (list, tuple)) and len(v) == 2:
        x, y = _num(v[0]), _num(v[1])
        if x is not None and y is not None:
            return [round(x, 2), round(y, 2)]
    return None


def clean_board(b, sport: str = "soccer") -> dict | None:
    """Chuẩn hóa board AI / bạn viết. Hỏng hoàn toàn → None (cảnh thành ảnh toàn màn hình)."""
    if isinstance(b, str):
        try:
            b = json.loads(b) if b.strip() else None
        except ValueError:
            return None
    if not isinstance(b, dict):
        return None
    views = BASE_VIEWS if sport == "baseball" else SOCCER_VIEWS
    out = {"view": b.get("view") if b.get("view") in views else None}
    if b.get("reset") in (True, "true", 1):
        out["reset"] = True
    for k in ("formation_a", "formation_b"):
        f = str(b.get(k) or "").strip()
        if sport != "baseball" and _formation(f):
            out[k] = f
    pl = []
    for p in (b.get("players") or [])[:30]:
        if not isinstance(p, dict) or not str(p.get("id") or p.get("pos") or "").strip():
            continue
        pid = str(p.get("id") or p.get("pos")).strip()[:8]
        q = {"id": pid, "team": "B" if str(p.get("team") or "A").upper().startswith("B") else "A"}
        pos = str(p.get("pos") or "").strip().upper()
        if pos in FIELDERS:
            q["pos"] = pos
        x, y = _num(p.get("x")), _num(p.get("y"))
        if x is not None and y is not None:
            q["x"], q["y"] = round(x, 2), round(y, 2)
        elif "pos" not in q and pid.upper() not in FIELDERS:
            continue
        lab = str(p.get("label") if p.get("label") not in (None, "") else (pos or pid)).strip()[:3]
        q["label"] = lab
        pl.append(q)
    if pl:
        out["players"] = pl
    bl = b.get("ball")
    if isinstance(bl, str) and bl.strip():
        out["ball"] = bl.strip()[:8]
    elif _pt(bl):
        out["ball"] = _pt(bl)
    mv = []
    for m in (b.get("moves") or [])[:10]:
        if not isinstance(m, dict) or m.get("type") not in BALL_MOVES + BODY_MOVES:
            continue
        q = {"type": m["type"]}
        for k in ("from", "who"):
            if str(m.get(k) or "").strip():
                q[k] = str(m[k]).strip()[:8]
        to = m.get("to")
        if _pt(to):
            q["to"] = _pt(to)
        elif isinstance(to, str) and to.strip():
            q["to"] = to.strip()[:8]
        elif m["type"] not in ("pitch",):
            continue
        t = m.get("t")
        if isinstance(t, (list, tuple)) and len(t) == 2 and _num(t[0]) is not None and _num(t[1]) is not None:
            a, c = max(0.0, min(1.0, float(t[0]))), max(0.0, min(1.0, float(t[1])))
            if c - a >= 0.03:
                q["t"] = [round(a, 3), round(c, 3)]
        mv.append(q)
    if mv:
        out["moves"] = mv
    zs = []
    for z in (b.get("zones") or [])[:6]:
        if not isinstance(z, dict):
            continue
        q = {"color": z.get("color") if z.get("color") in ZCOL else "yellow", "label": str(z.get("label") or "").strip()[:16]}
        if all(_num(z.get(k)) is not None for k in ("x0", "y0", "x1", "y1")):
            q.update({k: round(_num(z[k]), 2) for k in ("x0", "y0", "x1", "y1")})
        elif all(_num(z.get(k)) is not None for k in ("x", "y", "r")):
            q.update(x=round(_num(z["x"]), 2), y=round(_num(z["y"]), 2), r=round(_num(z["r"], 1, 60), 2))
        else:
            continue
        zs.append(q)
    if zs:
        out["zones"] = zs
    ls = []
    for ln in (b.get("lines") or [])[:3]:
        if isinstance(ln, dict) and _num(ln.get("y")) is not None:
            ls.append({"y": round(_num(ln["y"]), 2), "label": str(ln.get("label") or "").strip()[:16],
                       "color": ln.get("color") if ln.get("color") in ZCOL else "yellow"})
    if ls:
        out["lines"] = ls
    fc = [str(x).strip()[:8] for x in (b.get("focus") or []) if str(x).strip()][:4]
    if fc:
        out["focus"] = fc
    note = str(b.get("note") or "").strip()[:30]
    if note:
        out["note"] = note
    if not out["view"]:
        out.pop("view")
    return out if len(out) else None


def has_board(s: dict) -> bool:
    return isinstance(s.get("board"), dict) and bool(s["board"])


def _formation(f: str) -> list[int] | None:
    try:
        n = [int(x) for x in f.split("-")]
    except ValueError:
        return None
    return n if 2 <= len(n) <= 5 and sum(n) == 10 and all(1 <= x <= 6 for x in n) else None


def formation_players(f: str, team: str) -> dict:
    """11 người xếp theo sơ đồ (VD 4-3-3). Đội A ở nửa dưới tấn công lên, đội B ở nửa trên (đối xứng)."""
    lines = _formation(f) or [4, 4, 2]
    ys = {2: (24, 44), 3: (20, 33, 46), 4: (20, 29, 38, 47), 5: (18, 26, 33, 40, 47)}[len(lines)]
    out, k = {}, 1
    pts = [(50, 4)] + [(15 + 70 * (i + 0.5) / n, y) for n, y in zip(lines, ys) for i in range(n)]
    for x, y in pts:
        if team == "B":
            x, y = 100 - x, 100 - y
        out[f"{team}{k}"] = {"team": team, "label": str(k), "x": x, "y": y}
        k += 1
    return out


def _target(v, sport, pos_at, t, base_first=False):
    """Điểm đích của 1 di chuyển: tọa độ / id cầu thủ (vị trí của người đó lúc t) / tên điểm (GOAL, 2B…).
    base_first: người CHẠY tới "1B" = chạy tới gôn 1 (không phải tới chỗ người chặn gôn 1)."""
    if isinstance(v, list):
        return tuple(v)
    if isinstance(v, str) and base_first and sport == "baseball" and v.upper() in BASES:
        return BASES[v.upper()]
    if isinstance(v, str):
        p = pos_at(v, t)
        if p:
            return p
        key = v.upper()
        if sport == "baseball":
            if key in BASES:
                return BASES[key]
            if key in FIELDERS:
                return FIELDERS[key]
        elif key in SOCCER_SPOTS:
            return SOCCER_SPOTS[key]
    return None


class Board:
    """Trạng thái 1 cảnh sa bàn: vị trí cầu thủ và quả bóng theo thời gian u (0–1 của cảnh)."""

    def __init__(self, b: dict, start: dict, sport: str):
        self.b, self.sport = b, sport
        pl = {k: dict(v) for k, v in (start.get("players") or {}).items()}
        if b.get("formation_a") or b.get("formation_b") or b.get("reset"):
            pl = {}
            for team, key in (("A", "formation_a"), ("B", "formation_b")):
                if b.get(key):
                    pl.update(formation_players(b[key], team))
        for p in b.get("players") or []:
            q = dict(pl.get(p["id"], {}))
            q.update({k: p[k] for k in ("team", "label") if k in p})
            if "x" in p:
                q["x"], q["y"] = p["x"], p["y"]
            elif "x" not in q:
                src = FIELDERS.get(p.get("pos") or p["id"].upper())
                if not src:
                    continue
                q["x"], q["y"] = src
            pl[p["id"]] = q
        self.players = pl
        self.ball0 = b.get("ball", start.get("ball"))
        mv = [dict(m) for m in b.get("moves") or []]
        free = [m for m in mv if "t" not in m]
        for i, m in enumerate(free):                   # không ghi thời gian → lần lượt từng bước
            a = 0.08 + 0.84 * i / len(free)
            m["t"] = [a, a + 0.84 / len(free) * 0.92]
        self.moves = sorted(mv, key=lambda m: m["t"][0])
        self._busy = set()

    def pos(self, pid, u, depth=0):
        p = self.players.get(pid)
        if not p or depth > 3:
            return None
        x, y = p["x"], p["y"]
        for m in self.moves:
            if m["type"] not in BODY_MOVES or (m.get("who") or m.get("from")) != pid or u <= m["t"][0]:
                continue
            a, c = m["t"]
            to = _target(m.get("to"), self.sport, lambda q, tt: self.pos(q, tt, depth + 1) if q != pid else None, c,
                         base_first=m["type"] == "run")
            if not to:
                continue
            if m["type"] == "press":                   # áp sát: dừng cách đối thủ một chút
                dx, dy = to[0] - x, to[1] - y
                dd = math.hypot(dx, dy) or 1
                to = (to[0] - dx / dd * 3, to[1] - dy / dd * 3)
            k = _ease((u - a) / (c - a))
            x, y = x + (to[0] - x) * k, y + (to[1] - y) * k
        return (x, y)

    def ball(self, u):
        """(vị trí, độ cao 0–1 khi bay) của bóng lúc u, và người đang giữ bóng."""
        holder = self.ball0 if isinstance(self.ball0, str) and self.ball0 in self.players else None
        rest = tuple(self.ball0) if isinstance(self.ball0, list) else None
        for m in self.moves:
            if m["type"] not in BALL_MOVES:
                continue
            a, c = m["t"]
            if u < a:
                break
            src_id = m.get("from") or m.get("who") or holder
            src = self.pos(src_id, a) if src_id in self.players else rest
            if m["type"] == "pitch":
                src = src or (self.pos("P", a) or FIELDERS["P"])
                dest = _target(m.get("to") or "HOME", self.sport, self.pos, c) or BASES["HOME"]
            else:
                dest = _target(m.get("to"), self.sport, self.pos, c)
            if not src or not dest:
                continue
            if u < c:
                k = (u - a) / (c - a)
                k2 = _ease(k) if m["type"] in ("shot", "hit") else k
                hgt = math.sin(k * math.pi) * (1.0 if m["type"] == "hit" else 0.4 if m["type"] == "shot" else 0.15)
                return (src[0] + (dest[0] - src[0]) * k2, src[1] + (dest[1] - src[1]) * k2), hgt, None
            to = m.get("to") or ("C" if m["type"] == "pitch" else None)
            holder = to if isinstance(to, str) and to in self.players else None
            rest = None if holder else dest
        if holder:
            p = self.pos(holder, u)
            return ((p[0] + 1.4, p[1] + 1.4) if p else (50, 50)), 0.0, holder
        return (rest or (50, 50)), 0.0, None

    def end_state(self):
        _, _, holder = self.ball(1.0)
        bp = self.ball(1.0)[0]
        players = {k: {**v, "x": self.pos(k, 1.0)[0], "y": self.pos(k, 1.0)[1]} for k, v in self.players.items()}
        return {"players": players, "ball": holder or [round(bp[0], 2), round(bp[1], 2)]}


def _ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _pop(t):
    t = max(0.0, min(1.0, t))
    return (1 - (1 - t) ** 3) * (1 + 0.12 * math.sin(t * math.pi))


def plan(scenes: list[dict], sport: str) -> list[dict | None]:
    sport = "baseball" if sport == "baseball" else "soccer"
    views = BASE_VIEWS if sport == "baseball" else SOCCER_VIEWS
    out, state, cam = [], {}, None
    for s in scenes:
        b = s.get("board") if has_board(s) else None
        if not b:
            out.append(None)
            continue
        bd = Board(b, state, sport)
        if not bd.players:
            out.append(None)
            continue
        view = b.get("view") or (state.get("view") or "full")
        c1 = views.get(view, views["full"])
        out.append({"board": bd, "cam0": cam or c1, "cam1": c1, "sport": sport})
        state = {**bd.end_state(), "view": view}
        cam = c1
    return out


# ------------------------------------------------------------------ vẽ
@functools.lru_cache(maxsize=24)
def F(size: int):
    for name in ("NotoSansCJKjp-Black.otf", "NotoSansCJK-Black.ttc", "Montserrat-Black.ttf"):
        if (FONTS / name).exists():
            return ImageFont.truetype(str(FONTS / name), size)
    return ImageFont.load_default()


def text(d, xy, s, size, fill=WHITE, anchor="mm", stroke=0):
    d.text(xy, s, font=F(max(8, int(size))), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def fit_px(s, px, maxw):
    while px > 18 and F(px).getlength(s) > maxw:
        px -= 2
    return px


def to_world(x, y, sport):
    return (x * 0.68, y * 1.05) if sport == "soccer" else (x, y)


@functools.lru_cache(maxsize=1)
def _bands():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, TOP - 100], fill=(6, 16, 12, 255))
    for y in range(TOP - 100, TOP + 10):
        d.line([(0, y), (W, y)], fill=(6, 16, 12, int(255 * (TOP + 10 - y) / 110)))
    for y in range(BOT - 30, H):
        d.line([(0, y), (W, y)], fill=(6, 16, 12, int(255 * min(1, (y - BOT + 30) / 140))))
    return im


def _dashed(d, pts, fill, width, dash=16, gap=11):
    acc, on = 0.0, True
    for p, q in zip(pts, pts[1:]):
        L = math.dist(p, q)
        pos = 0.0
        while pos < L - 1e-6:
            step = min((dash if on else gap) - acc, L - pos)
            if on:
                a = (p[0] + (q[0] - p[0]) * pos / L, p[1] + (q[1] - p[1]) * pos / L)
                c = (p[0] + (q[0] - p[0]) * (pos + step) / L, p[1] + (q[1] - p[1]) * (pos + step) / L)
                d.line([a, c], fill=fill, width=width)
            pos += step
            acc += step
            if acc >= (dash if on else gap) - 1e-6:
                acc, on = 0.0, not on


def _head(d, p, q, fill, size):
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    d.polygon([(q[0] + size * math.cos(ang), q[1] + size * math.sin(ang)),
               (q[0] + size * 0.6 * math.cos(ang + 2.4), q[1] + size * 0.6 * math.sin(ang + 2.4)),
               (q[0] + size * 0.6 * math.cos(ang - 2.4), q[1] + size * 0.6 * math.sin(ang - 2.4))], fill=fill)


def draw_soccer(d, P, s):
    for k in range(14):
        a, b = P(0, (k + 1) * 7.5), P(68, k * 7.5)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=(30, 118, 66) if k % 2 else (34, 130, 74))
    lw = max(3, int(s * 0.16))
    L = (236, 246, 236)

    def line(*pts):
        d.line([P(*p) for p in pts], fill=L, width=lw, joint="curve")
    line((0, 0), (68, 0), (68, 105), (0, 105), (0, 0))
    line((0, 52.5), (68, 52.5))
    for y0, sg in ((0, 1), (105, -1)):
        line((13.84, y0), (13.84, y0 + sg * 16.5), (54.16, y0 + sg * 16.5), (54.16, y0))
        line((24.84, y0), (24.84, y0 + sg * 5.5), (43.16, y0 + sg * 5.5), (43.16, y0))
        g0, g1 = P(30.34, y0), P(37.66, y0 - sg * 2)
        d.rectangle([min(g0[0], g1[0]), min(g0[1], g1[1]), max(g0[0], g1[0]), max(g0[1], g1[1])], outline=WHITE, width=lw + 2)
        pk = P(34, y0 + sg * 11)
        d.ellipse([pk[0] - lw, pk[1] - lw, pk[0] + lw, pk[1] + lw], fill=L)
        r = 9.15 * s
        st, en = (217, 323) if sg < 0 else (37, 143)
        d.arc([pk[0] - r, pk[1] - r, pk[0] + r, pk[1] + r], st, en, fill=L, width=lw)
    c = P(34, 52.5)
    r = 9.15 * s
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=L, width=lw)


def draw_baseball(d, P, s):
    hx, hy = BASES["HOME"]
    fan = [P(hx, hy)] + [P(hx + 88 * math.cos(math.radians(a)), hy + 88 * math.sin(math.radians(a))) for a in range(45, 136, 3)]
    d.polygon(fan, fill=(34, 128, 72))
    dirt = [P(hx, hy)] + [P(hx + 34 * math.cos(math.radians(a)), hy + 34 * math.sin(math.radians(a))) for a in range(45, 136, 5)]
    d.polygon(dirt, fill=(176, 128, 84))
    inner = [P(*BASES["HOME"]), P(*BASES["1B"]), P(*BASES["2B"]), P(*BASES["3B"])]
    cx, cy = BASES["MOUND"]
    inner = [P(cx + (x - cx) * 0.78, cy + (y - cy) * 0.78) for x, y in (BASES["HOME"], BASES["1B"], BASES["2B"], BASES["3B"])]
    d.polygon(inner, fill=(38, 138, 78))
    m = P(*BASES["MOUND"])
    r = 3.2 * s
    d.ellipse([m[0] - r, m[1] - r, m[0] + r, m[1] + r], fill=(176, 128, 84))
    hp = P(hx, hy)
    r = 4.5 * s
    d.ellipse([hp[0] - r, hp[1] - r, hp[0] + r, hp[1] + r], fill=(176, 128, 84))
    lw = max(3, int(s * 0.18))
    for a in (45, 135):
        d.line([P(hx, hy), P(hx + 88 * math.cos(math.radians(a)), hy + 88 * math.sin(math.radians(a)))], fill=WHITE, width=lw)
    for k in ("1B", "2B", "3B"):
        x, y = P(*BASES[k])
        q = max(7, 1.1 * s)
        d.polygon([(x, y - q), (x + q, y), (x, y + q), (x - q, y)], fill=WHITE)
    q = max(7, 1.1 * s)
    d.polygon([(hp[0] - q, hp[1] - q * 0.4), (hp[0] + q, hp[1] - q * 0.4), (hp[0] + q, hp[1] + q * 0.3),
               (hp[0], hp[1] + q), (hp[0] - q, hp[1] + q * 0.3)], fill=WHITE)
    d.rectangle([m[0] - q, m[1] - q * 0.25, m[0] + q, m[1] + q * 0.25], fill=WHITE)


class Painter:
    def __init__(self, it: dict, dur: float, title: str, lang: str, teams=("", "")):
        self.it, self.D, self.title, self.lang, self.teams = it, dur, title, lang, teams
        self.bd: Board = it["board"]
        self.sport = it["sport"]

    def cam(self, t):
        c0, c1 = self.it["cam0"], self.it["cam1"]
        u = _ease(t / 0.8)
        lw = math.exp(math.log(c0[2]) + (math.log(c1[2]) - math.log(c0[2])) * u)
        return c0[0] + (c1[0] - c0[0]) * u, c0[1] + (c1[1] - c0[1]) * u, lw

    def frame(self, t: float) -> Image.Image:
        bd, sport = self.bd, self.sport
        u = max(0.0, min(1.0, t / max(0.1, self.D)))
        cx, cy, s = self.cam(t)

        def P(x, y):                    # tọa độ thế giới (mét / đơn vị) → điểm ảnh
            return (W / 2 + (x - cx) * s, MID - (y - cy) * s)

        def Q(p):                       # tọa độ board 0–100 → điểm ảnh
            return P(*to_world(p[0], p[1], sport))
        img = Image.new("RGBA", (W, H), (10, 34, 24, 255))
        d = ImageDraw.Draw(img)
        (draw_baseball if sport == "baseball" else draw_soccer)(d, P, s)
        b = bd.b
        over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(over)
        za = _ease(t / 0.5)
        for z in b.get("zones") or []:
            col = ZCOL[z["color"]]
            if "x0" in z:
                a, c = Q((z["x0"], z["y0"])), Q((z["x1"], z["y1"]))
                box = [min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])]
                od.rectangle(box, fill=col + (int(70 * za),), outline=col + (int(230 * za),), width=4)
                lx, ly = (box[0] + box[2]) / 2, box[1] + 30
            else:
                c = Q((z["x"], z["y"]))
                r = z["r"] * (0.68 if sport == "soccer" else 1) * s
                od.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=col + (int(70 * za),), outline=col + (int(230 * za),), width=4)
                lx, ly = c[0], c[1] - r - 26
            if z.get("label"):
                text(od, (lx, ly), z["label"], fit_px(z["label"], 38, 460), fill=(255, 255, 255, int(255 * za)), stroke=6)
        for ln in b.get("lines") or []:
            col = ZCOL[ln["color"]]
            y = Q((0, ln["y"]))[1]
            _dashed(od, [Q((0, ln["y"])), Q((100, ln["y"]))], col + (int(255 * za),), 6, 22, 14)
            if ln.get("label"):
                text(od, (W - 40, y - 30), ln["label"], fit_px(ln["label"], 36, 520), fill=col, anchor="rm", stroke=5)
        w = max(5, int(s * (0.3 if sport == "soccer" else 0.34)))
        for m in bd.moves:
            a, c = m["t"]
            if u <= a:
                continue
            k = min(1.0, (u - a) / (c - a))
            pts = self._path(m, k)
            if len(pts) < 2:
                continue
            q = [Q(p) for p in pts]
            tp = m["type"]
            if tp in ("pass", "throw", "pitch"):
                _dashed(od, q, GOLD, w)
            elif tp in ("shot", "hit"):
                od.line(q, fill=GOLD, width=w + 4, joint="curve")
            elif tp == "dribble":
                od.line(q, fill=(240, 60, 60), width=w, joint="curve")
            else:
                col = WHITE if tp == "run" else (255, 140, 60)
                _dashed(od, q, col, max(4, w - 1), 12, 10)
                if k > 0.08:
                    _head(od, q[-2], q[-1], col, max(20, int(s * 1.5)))
        img.alpha_composite(over.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(2)).resize((W, H)))
        img.alpha_composite(over)
        d = ImageDraw.Draw(img)
        R = max(22 if sport == "soccer" else 28, min(46, s * (1.5 if sport == "soccer" else 1.6)))
        appear = _pop(t / 0.45) if self.it["cam0"] is self.it["cam1"] else 1.0
        focus = set(b.get("focus") or [])
        bp, hgt, holder = bd.ball(u)
        for pid, p in sorted(bd.players.items(), key=lambda kv: kv[1]["team"] == "A"):
            x, y = Q(bd.pos(pid, u))
            r = R * appear
            if r < 2:
                continue
            if pid in focus:
                rr = r + 10 + 5 * math.sin(t * 7)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=GOLD, width=6)
            d.ellipse([x - r, y - r, x + r, y + r], fill=TEAM[p["team"]], outline=WHITE, width=max(3, int(r / 7)))
            lab = p.get("label", "")
            fs = r * (1.15 if len(lab) <= 1 else 0.9 if len(lab) == 2 else 0.7)
            text(d, (x, y + 1), lab, fs)
        bx, by = Q(bp)
        br = max(10, s * 0.55) * (1 + 0.9 * hgt)
        if hgt > 0.05:
            sh = max(6, br * 0.8)
            d.ellipse([bx - sh, by - sh * 0.5 + br * 1.2 * hgt * 2, bx + sh, by + sh * 0.5 + br * 1.2 * hgt * 2], fill=(0, 0, 0, 90))
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=WHITE, outline=(25, 25, 25), width=3)
        img.alpha_composite(_bands())
        d = ImageDraw.Draw(img)
        if self.title:
            text(d, (W // 2, 150), self.title, fit_px(self.title, 66, 980), fill=GOLD, stroke=6)
        ta, tb = self.teams
        if ta or tb:
            items = [(ta, TEAM["A"]), (tb, TEAM["B"])]
            widths = [F(38).getlength(n) + 60 for n, _ in items if n]
            x = W / 2 - (sum(widths) + 40 * (len(widths) - 1)) / 2
            for (n, col) in items:
                if not n:
                    continue
                d.ellipse([x, 222, x + 34, 256], fill=col, outline=WHITE, width=3)
                text(d, (x + 48, 239), n, 38, anchor="lm", fill=(230, 236, 230))
                x += F(38).getlength(n) + 100
        note = b.get("note")
        if note:
            a = _ease((t - 0.2) / 0.35)
            px = fit_px(note, 44, 900)
            tw = F(px).getlength(note) + 60
            y = BOT - 70 + int(30 * (1 - a))
            d.rounded_rectangle([W / 2 - tw / 2, y - 40, W / 2 + tw / 2, y + 40], radius=20, fill=(0, 0, 0, int(210 * a)),
                                outline=GOLD + (int(255 * a),), width=3)
            text(d, (W / 2, y), note, px, fill=GOLD + (int(255 * a),))
        text(d, (W - 30, TOP + 30), DIAGRAM.get(self.lang, "Diagram"), 26, fill=(220, 230, 220, 170), anchor="rm", stroke=3)
        return img

    def _path(self, m, k):
        bd, n = self.bd, 24
        a, c = m["t"]
        if m["type"] in BODY_MOVES:
            pid = m.get("who") or m.get("from")
            return [p for p in (bd.pos(pid, a + (c - a) * k * i / n) for i in range(n + 1)) if p]
        pts = []
        for i in range(n + 1):
            uu = a + (c - a) * k * i / n
            pts.append(bd.ball(min(uu, c - 1e-4))[0])
        return pts


def board_part(it: dict, dur: float, out: Path, title: str, lang: str, teams=("", ""), venc=None) -> None:
    """Dựng 1 cảnh sa bàn thành file video (cùng chuẩn với các mảnh khác để nối thẳng)."""
    from .config import ffmpeg_bin
    pa = Painter(it, dur, title, lang, teams)
    n = max(2, round(dur * FPS))
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-frames:v", str(n), "-r", str(FPS),
           *(venc or ["-c:v", "libx264", "-pix_fmt", "yuv420p"]), "-an", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(n):
            proc.stdin.write(pa.frame(i / FPS).convert("RGB").tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg lỗi (sa bàn):\n" + err[-800:])
