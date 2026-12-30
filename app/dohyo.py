"""⚪ Bố cục Võ đài sumo (土俵図解): võ đài nhìn từ trên xuống, 2 rikishi chuyển động theo từng bước của trận thật
(立ち合い → né / nắm まわし → đẩy / quăng…) kèm mũi tên, vòng khoanh, hộp số liệu và dấu triện 決まり手.

Mỗi cảnh có "bout" = 1 bước (phase). Vị trí 2 người nối tiếp từ cảnh trước; cách thắng (đẩy ra / ép ra / quăng / kéo ngã /
xoay người ở mép) lấy từ screen.family hoặc tên kỹ thuật. Cảnh không có "bout" là ảnh / video thật toàn màn hình
(cảnh mở đầu nên là ảnh / video thật của trận đó)."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONTS, FPS, H, W

SUB_Y = 1640
Y0 = 900                                  # tâm võ đài trên màn hình
RING = 2.275                              # bán kính vòng 俵 (m)
PHASES = ("intro", "ifstraight", "tachiai", "dodge", "grip", "drive", "throw", "slap", "finish", "summary")
FAMILIES = ("push", "force", "throw", "slap", "pivot")
GRIPS = ("shitate", "uwate", "morozashi")
FAMILY_OF = {      # 決まり手 → kiểu biên đạo
    "押し出し": "push", "突き出し": "push", "押し倒し": "push", "突き倒し": "push", "送り出し": "push",
    "寄り切り": "force", "寄り倒し": "force", "極め出し": "force", "吊り出し": "force", "浴びせ倒し": "force",
    "上手投げ": "throw", "下手投げ": "throw", "すくい投げ": "throw", "小手投げ": "throw", "上手出し投げ": "throw",
    "下手出し投げ": "throw", "首投げ": "throw", "一本背負い": "throw", "掛け投げ": "throw", "外掛け": "throw",
    "内掛け": "throw", "渡し込み": "force",
    "はたき込み": "slap", "引き落とし": "slap", "突き落とし": "slap", "肩透かし": "slap", "叩き込み": "slap",
    "うっちゃり": "pivot", "打っ棄り": "pivot",
}
GRIP_OF = {"下手投げ": "shitate", "下手出し投げ": "shitate", "すくい投げ": "shitate", "上手投げ": "uwate",
           "上手出し投げ": "uwate", "小手投げ": "uwate", "寄り切り": "morozashi"}

GOLD, WHITE, RED, CYAN = (255, 210, 70), (255, 255, 255), (235, 60, 55), (90, 220, 255)
SKIN, SKIN_D = (238, 196, 160), (150, 105, 80)
COL = {"W": (40, 70, 160), "L": (120, 40, 120)}          # まわし: người thắng 紺, người thua 紫

T = {   # chữ trên võ đài theo ngôn ngữ
    "diagram": {"ja": "土俵図解", "ko": "씨름판 도해", "en": "Ring diagram", "en_gb": "Ring diagram", "de": "Ring-Grafik", "fr": "Le dohyō"},
    "east": {"ja": "東", "ko": "동", "en": "East", "en_gb": "East", "de": "Ost", "fr": "Est"},
    "west": {"ja": "西", "ko": "서", "en": "West", "en_gb": "West", "de": "West", "fr": "Ouest"},
    "ifstraight": {"ja": "もしも まっすぐ当たったら", "ko": "만약 정면으로 부딪혔다면", "en": "If they met head-on",
                   "en_gb": "If they'd met head-on", "de": "Frontal wäre es so gelaufen", "fr": "En face à face"},
    "ratio": {"ja": "押す力 約{r}倍", "ko": "미는 힘 약 {r}배", "en": "{r}x the push", "en_gb": "{r}x the push",
              "de": "{r}-fache Schubkraft", "fr": "{r}× plus de poussée"},
    "edge": {"ja": "土俵際", "ko": "씨름판 끝", "en": "The edge", "en_gb": "The edge", "de": "Der Rand", "fr": "Le bord"},
    "dodge": {"ja": "ななめ横へ", "ko": "비스듬히 옆으로", "en": "Step aside", "en_gb": "Step aside", "de": "Schräg zur Seite",
              "fr": "Pas de côté"},
    "drive": {"ja": "前へ出る", "ko": "앞으로 민다", "en": "Drive forward", "en_gb": "Drive forward", "de": "Nach vorne",
              "fr": "En avant"},
    "momentum": {"ja": "勢い そのまま", "ko": "그대로 밀려 나감", "en": "Momentum carries on", "en_gb": "Momentum carries on",
                 "de": "Schwung geht weiter", "fr": "L'élan continue"},
    "throw": {"ja": "回る力に変える", "ko": "회전하는 힘으로", "en": "Turned into rotation", "en_gb": "Turned into rotation",
              "de": "In Drehung verwandelt", "fr": "Transformé en rotation"},
    "slap": {"ja": "勢いを利用", "ko": "상대의 힘을 이용", "en": "Using their momentum", "en_gb": "Using their momentum",
             "de": "Schwung ausgenutzt", "fr": "Utiliser l'élan"},
    "kimarite": {"ja": "決まり手", "ko": "결정 기술", "en": "Winning move", "en_gb": "Winning move", "de": "Siegtechnik",
                 "fr": "Technique gagnante"},
    "shitate": {"ja": "下手（まわしの内側）", "ko": "안쪽 샅바(시타테)", "en": "Inside grip (shitate)", "en_gb": "Inside grip (shitate)",
                "de": "Innengriff (Shitate)", "fr": "Prise intérieure (shitate)"},
    "uwate": {"ja": "上手（まわしの外側）", "ko": "바깥 샅바(우와테)", "en": "Outside grip (uwate)", "en_gb": "Outside grip (uwate)",
              "de": "Außengriff (Uwate)", "fr": "Prise extérieure (uwate)"},
    "morozashi": {"ja": "もろ差し（両手が内側）", "ko": "양손 안쪽(모로자시)", "en": "Double inside grip", "en_gb": "Double inside grip",
                  "de": "Doppelter Innengriff", "fr": "Double prise intérieure"},
}


def tr(key: str, lang: str) -> str:
    d = T[key]
    return d.get(lang) or d["ja"]


# ------------------------------------------------------------------ chuẩn hóa dữ liệu
def _short(v, n):
    return str(v or "").strip().replace("\n", " ")[:n]


def clean_bout(v) -> dict | None:
    """"bout" của 1 cảnh: {"phase", "grip"?, "note"?, "badge"?}. Sai / thiếu phase → None (cảnh ảnh / video thường)."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except (ValueError, TypeError):
            return None
    if not isinstance(v, dict):
        return None
    ph = str(v.get("phase") or "").strip().lower()
    if ph not in PHASES:
        return None
    out = {"phase": ph}
    g = str(v.get("grip") or "").strip().lower()
    if g in GRIPS:
        out["grip"] = g
    if v.get("note"):
        out["note"] = _short(v["note"], 16)
    from .analysis import clean_badge
    b = clean_badge(v.get("badge"))
    if b:
        out["badge"] = b
    return out


def has_bout(s: dict) -> bool:
    b = s.get("bout")
    return isinstance(b, dict) and b.get("phase") in PHASES


def _kg(v) -> float | None:
    try:
        x = float(str(v).replace("kg", "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return None
    return x if 60 <= x <= 320 else None


def clean_screen(sc: dict | None) -> dict:
    """Chữ trên màn hình của bố cục: title, east / west (tên), east_kg / west_kg, winner (east / west), kimarite, family."""
    sc = dict(sc or {})
    out = {k: v for k, v in sc.items() if k not in ("east", "west", "east_kg", "west_kg", "winner", "kimarite", "kimarite_ja", "family")}
    for k in ("east", "west"):
        out[k] = _short(sc.get(k), 10)
        kg = _kg(sc.get(f"{k}_kg"))
        out[f"{k}_kg"] = int(round(kg)) if kg else ""
    out["winner"] = "west" if str(sc.get("winner") or "").strip().lower() in ("west", "w", "西", "서") else "east"
    out["kimarite"] = _short(sc.get("kimarite"), 12)
    out["kimarite_ja"] = _short(sc.get("kimarite_ja") or sc.get("kimarite"), 12)
    fam = str(sc.get("family") or "").strip().lower()
    out["family"] = fam if fam in FAMILIES else ""
    return out


def family(screen: dict) -> str:
    sc = screen or {}
    if sc.get("family") in FAMILIES:
        return sc["family"]
    k = str(sc.get("kimarite_ja") or sc.get("kimarite") or "")
    for name, fam in FAMILY_OF.items():
        if name in k:
            return fam
    return "force"


def default_grip(screen: dict) -> str:
    k = str((screen or {}).get("kimarite_ja") or (screen or {}).get("kimarite") or "")
    for name, g in GRIP_OF.items():
        if name in k:
            return g
    return "shitate" if family(screen) == "throw" else "morozashi"


def _radius(kg) -> float:
    kg = _kg(kg)
    if not kg:
        return 0.40
    return max(0.30, min(0.52, 0.30 + (kg - 100) / 100 * 0.18))


# ------------------------------------------------------------------ biên đạo
def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _pop(t):
    t = max(0.0, min(1.0, t))
    return (1 - (1 - t) ** 3) * (1 + 0.12 * math.sin(t * math.pi))


def _dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def _unit(a, b):
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    n = math.hypot(dx, dy) or 1.0
    return dx / n, dy / n


def _face(a, b):
    return math.atan2(b["y"] - a["y"], b["x"] - a["x"])


def _to_edge(p, u, r, extra=0.0):
    """Đi từ p theo hướng u tới khi cách tâm RING - r*0.4 + extra."""
    target = RING - r * 0.4 + extra
    bx = p["x"] * u[0] + p["y"] * u[1]
    c = p["x"] ** 2 + p["y"] ** 2 - target ** 2
    s = -bx + math.sqrt(max(0.0, bx * bx - c))
    return {"x": p["x"] + u[0] * s, "y": p["y"] + u[1] * s}


def _start(rw, rl):
    return ({"x": 0.0, "y": 0.85, "a": -math.pi / 2, "fall": 0.0, "fd": 0.0},
            {"x": 0.0, "y": -0.85, "a": math.pi / 2, "fall": 0.0, "fd": 0.0})


def plan(scenes: list[dict], screen: dict | None) -> list[dict | None]:
    """Mỗi cảnh có "bout" → {phase, w0, l0, w1, l1, rot?, cam0, cam1, ...}; cảnh khác → None."""
    sc = clean_screen(screen)
    fam = family(sc)
    win = sc["winner"]
    lose = "west" if win == "east" else "east"
    rw, rl = _radius(sc.get(f"{win}_kg")), _radius(sc.get(f"{lose}_kg"))
    kw, kl = _kg(sc.get(f"{win}_kg")), _kg(sc.get(f"{lose}_kg"))
    W_, L_ = _start(rw, rl)
    grip = ""
    cam = (0.0, 0.0, 190.0)
    out = []
    for s in scenes:
        b = s.get("bout") if has_bout(s) else None
        if not b:
            out.append(None)
            continue
        ph = b["phase"]
        w0, l0 = dict(W_), dict(L_)
        w1, l1 = dict(W_), dict(L_)
        rot = None
        cam1 = (0.0, 0.0, 190.0)
        if ph == "tachiai":
            mid = 0.02
            w1.update(x=0.0, y=mid + rw * 0.98, a=-math.pi / 2)
            l1.update(x=0.0, y=mid - rl * 0.98, a=math.pi / 2)
        elif ph == "dodge":
            ly = min(1.2, l0["y"] + 0.9)
            l1.update(y=ly, x=l0["x"])
            side = (rw + rl) * 0.97
            w1.update(x=l1["x"] + side * 0.96, y=ly - side * 0.28)
            w1["a"] = _face(w1, l1)
        elif ph == "grip":
            grip = b.get("grip") or grip or default_grip(sc)
            if _dist(w0, l0) > rw + rl + 0.05:
                u = _unit(w0, l0)
                w1.update(x=l0["x"] - u[0] * (rw + rl), y=l0["y"] - u[1] * (rw + rl))
            w1["a"] = _face(w1, l1)
            l1["a"] = _face(l1, w1)
            mx, my = (w1["x"] + l1["x"]) / 2, (w1["y"] + l1["y"]) / 2
            cam1 = (mx, my, 300.0)
        elif ph == "drive":
            u = _unit(w0, l0)
            l1.update(_to_edge(l0, u, rl))
            w1.update(x=l1["x"] - u[0] * (rw + rl), y=l1["y"] - u[1] * (rw + rl))
            w1["a"], l1["a"] = _face(w1, l1), _face(l1, w1)
            cam1 = (l1["x"] * 0.35, l1["y"] * 0.35, 200.0)
        elif ph in ("throw", "slap") or (ph == "finish" and fam in ("throw", "slap", "pivot") and not L_["fall"]):
            kind = ph if ph != "finish" else ("slap" if fam == "slap" else "throw")
            if kind == "throw" or fam == "pivot":
                if _dist(w0, l0) > rw + rl + 0.1:          # chưa sát người → áp sát trước rồi quăng
                    u = _unit(w0, l0)
                    w0 = dict(w0, x=l0["x"] - u[0] * (rw + rl), y=l0["y"] - u[1] * (rw + rl))
                sweep = math.radians(150)
                rx, ry = l0["x"] - w0["x"], l0["y"] - w0["y"]
                fx = w0["x"] + rx * math.cos(sweep) - ry * math.sin(sweep)
                fy = w0["y"] + rx * math.sin(sweep) + ry * math.cos(sweep)
                rot = {"cx": w0["x"], "cy": w0["y"], "rx": rx, "ry": ry, "sweep": sweep}
                w1 = dict(w0, a=w0["a"] + sweep * 0.7)
                fd = math.atan2(fy - w0["y"], fx - w0["x"])
                l1 = dict(l0, x=fx, y=fy, a=l0["a"] + sweep * 1.1, fall=1.0, fd=fd)
                cam1 = (w0["x"] * 0.6, w0["y"] * 0.6, 215.0)
            else:                                           # はたき込み: lùi / né, người kia đổ về trước
                u = _unit(w0, l0)
                w1 = dict(w0, x=w0["x"] - u[0] * 0.35 + u[1] * 0.35, y=w0["y"] - u[1] * 0.35 - u[0] * 0.35)
                fwd = l0["a"]
                l1 = dict(l0, x=l0["x"] + math.cos(fwd) * 0.6, y=l0["y"] + math.sin(fwd) * 0.6, fall=1.0, fd=fwd)
                w1["a"] = _face(w1, l1)
        elif ph == "finish":                                # đẩy / ép ra ngoài 俵
            if not L_["fall"]:
                u = _unit(w0, l0) if _dist(w0, l0) > 0.05 else (0.0, -1.0)
                l1.update(_to_edge(l0, u, rl, extra=rl * 0.4 + 0.75))
                w1.update(_to_edge(w0 if _dist(w0, l0) < rw + rl + 0.3 else l0, u, rw, extra=-0.05))
                if _dist(w1, l1) < rw + rl:
                    w1.update(x=l1["x"] - u[0] * (rw + rl + 0.15), y=l1["y"] - u[1] * (rw + rl + 0.15))
            cam1 = (0.0, 0.0, 180.0)
        elif ph == "summary":
            cam1 = (0.0, 0.0, 190.0)
        out.append({"phase": ph, "bout": b, "w0": w0, "l0": l0, "w1": w1, "l1": l1, "rot": rot, "grip": grip,
                    "cam0": cam, "cam1": cam1, "rw": rw, "rl": rl, "kw": kw, "kl": kl, "screen": sc, "family": fam,
                    "summary": s.get("summary") if isinstance(s.get("summary"), dict) else None})
        W_, L_ = w1, l1
        cam = cam1
    return out


# ------------------------------------------------------------------ vẽ
_fc: dict = {}


def F(size: int, serif: bool = False):
    size = max(8, int(size))
    k = (size, serif)
    if k not in _fc:
        name = "NotoSerifCJKjp-Black.otf" if serif else "NotoSansCJKjp-Black.otf"
        try:
            _fc[k] = ImageFont.truetype(str(FONTS / name), size)
        except OSError:
            _fc[k] = ImageFont.load_default()
    return _fc[k]


def text(d, xy, s, size, fill=WHITE, anchor="mm", stroke=0, serif=False, sfill=(0, 0, 0)):
    d.text(xy, s, font=F(size, serif), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sfill)


def fit_size(s, size, maxw, serif=False, stroke=0):
    while size > 20 and F(size, serif).getbbox(s, stroke_width=stroke)[2] > maxw:
        size -= 2
    return size


class Cam:
    def __init__(self, cx, cy, k):
        self.cx, self.cy, self.k = cx, cy, k

    def P(self, x, y):
        return (W / 2 + (x - self.cx) * self.k, Y0 + (y - self.cy) * self.k)


def _ell(c, x, y, ax, ay, ang, n=40):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        u = 2 * math.pi * i / n
        lx, ly = ay * math.cos(u), ax * math.sin(u)
        pts.append(c.P(x + lx * ca - ly * sa, y + lx * sa + ly * ca))
    return pts


def draw_dohyo(img, c):
    d = ImageDraw.Draw(img)
    s = 3.35
    d.polygon([c.P(-s, -s), c.P(s, -s), c.P(s, s), c.P(-s, s)], fill=(150, 98, 62))
    s2 = 3.1
    d.polygon([c.P(-s2, -s2), c.P(s2, -s2), c.P(s2, s2), c.P(-s2, s2)], fill=(176, 120, 80))
    R = RING
    d.ellipse([*c.P(-R - 0.32, -R - 0.32), *c.P(R + 0.32, R + 0.32)], fill=(196, 150, 105))
    d.ellipse([*c.P(-R - 0.12, -R - 0.12), *c.P(R + 0.12, R + 0.12)], fill=(222, 202, 150), outline=(170, 145, 100),
              width=max(1, int(c.k * 0.02)))
    for i in range(40):                                   # bó rơm 俵
        a = 2 * math.pi * i / 40
        d.line([c.P((R - 0.1) * math.cos(a), (R - 0.1) * math.sin(a)), c.P((R + 0.1) * math.cos(a), (R + 0.1) * math.sin(a))],
               fill=(185, 160, 110), width=max(1, int(c.k * 0.012)))
    d.ellipse([*c.P(-R + 0.1, -R + 0.1), *c.P(R - 0.1, R - 0.1)], fill=(214, 182, 134))
    d.ellipse([*c.P(-R * 0.75, -R * 0.75), *c.P(R * 0.75, R * 0.75)], fill=(218, 188, 140))
    for sy in (-0.35, 0.35):                              # 仕切り線
        d.line([c.P(-0.45, sy), c.P(0.45, sy)], fill=(250, 250, 245), width=max(2, int(c.k * 0.06)))
    for (x, y), col in zip([(-3.6, -3.6), (3.6, -3.6), (3.6, 3.6), (-3.6, 3.6)],
                           [(20, 20, 20), (40, 110, 200), (220, 50, 45), (245, 245, 245)]):   # 四房
        px, py = c.P(x, y)
        r = c.k * 0.16
        d.ellipse([px - r, py - r, px + r, py + r], fill=col, outline=(0, 0, 0), width=3)


def draw_rikishi(img, c, st, r, mcol, grip_pt=None, alpha=1.0):
    x, y, ang, fall, fdir = st["x"], st["y"], st["a"], st.get("fall", 0.0), st.get("fd", 0.0)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    ca, sa = math.cos(ang), math.sin(ang)
    if fall > 0.02:
        fx, fy = math.cos(fdir), math.sin(fdir)
        L = 0.8 * r + fall * 0.75
        cx_, cy_ = x + fx * fall * 0.35, y + fy * fall * 0.35
        d.polygon(_ell(c, cx_ + 0.06, cy_ + 0.09, r * 1.0, L, fdir), fill=(0, 0, 0, 70))
        d.polygon(_ell(c, cx_, cy_, r * 0.98, L, fdir), fill=SKIN, outline=SKIN_D)
        band = [c.P(cx_ + fx * u * 0.12 - fy * v * r, cy_ + fy * u * 0.12 + fx * v * r)
                for u, v in ((-1, -0.95), (1, -0.95), (1, 0.95), (-1, 0.95))]
        d.polygon(band, fill=mcol, outline=(15, 15, 25))
        hx, hy = cx_ + fx * (L + 0.05), cy_ + fy * (L + 0.05)
        px, py = c.P(hx, hy)
        q = c.k * 0.13
        d.ellipse([px - q, py - q, px + q, py + q], fill=(25, 22, 22), outline=(0, 0, 0), width=2)
    else:
        d.polygon(_ell(c, x + 0.06, y + 0.09, r * 1.05, 0.85 * r, ang), fill=(0, 0, 0, 70))
        d.polygon(_ell(c, x - ca * r * 0.3, y - sa * r * 0.3, r * 0.82, 0.55 * r, ang), fill=mcol, outline=(15, 15, 25))
        kx, ky = x - ca * r * 0.82, y - sa * r * 0.82
        d.polygon(_ell(c, kx, ky, r * 0.2, r * 0.13, ang), fill=tuple(int(v * 0.7) for v in mcol), outline=(15, 15, 25))
        for side in (-1, 1):                              # tay
            if grip_pt and side in grip_pt:
                hx, hy = grip_pt[side]
            else:
                hx = x + ca * r * 1.0 - sa * side * r * 0.62
                hy = y + sa * r * 1.0 + ca * side * r * 0.62
            sx, sy = x - sa * side * r * 0.82, y + ca * side * r * 0.82
            w = max(4, int(c.k * 0.17))
            d.line([c.P(sx, sy), c.P(hx, hy)], fill=SKIN_D, width=w + 6)
            d.line([c.P(sx, sy), c.P(hx, hy)], fill=SKIN, width=w)
            px, py = c.P(hx, hy)
            q = w * 0.62
            d.ellipse([px - q, py - q, px + q, py + q], fill=SKIN, outline=SKIN_D, width=3)
        d.polygon(_ell(c, x, y, r, 0.78 * r, ang), fill=SKIN, outline=SKIN_D)
        d.polygon(_ell(c, x - ca * r * 0.12, y - sa * r * 0.12, r * 0.6, 0.4 * r, ang), fill=(246, 212, 182))
        hx, hy = x + ca * r * 0.15, y + sa * r * 0.15
        px, py = c.P(hx, hy)
        q = c.k * 0.135
        fx_, fy_ = c.P(hx + ca * 0.05, hy + sa * 0.05)
        d.ellipse([fx_ - q * 0.85, fy_ - q * 0.85, fx_ + q * 0.85, fy_ + q * 0.85], fill=(225, 180, 145), outline=SKIN_D)
        d.ellipse([px - q, py - q, px + q, py + q], fill=(28, 24, 24), outline=(0, 0, 0), width=2)
        d.polygon(_ell(c, hx - ca * 0.02, hy - sa * 0.02, 0.035, 0.11, ang, 20), fill=(70, 64, 64))
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(lay)


def arrow(img, pts, col, w=14, alpha=1.0, head=34):
    if len(pts) < 2 or alpha <= 0.01:
        return
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.line(pts, fill=(0, 0, 0, 140), width=w + 8, joint="curve")
    d.line(pts, fill=col, width=w, joint="curve")
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    a = math.atan2(y1 - y0, x1 - x0)
    tip = (x1 + math.cos(a) * head * 0.5, y1 + math.sin(a) * head * 0.5)
    lp = (x1 + math.cos(a + 2.5) * head, y1 + math.sin(a + 2.5) * head)
    rp = (x1 + math.cos(a - 2.5) * head, y1 + math.sin(a - 2.5) * head)
    d.polygon([tip, lp, rp], fill=col, outline=(0, 0, 0))
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(lay)


def tag(img, xy, s, col, k=1.0, size=38, fg=(0, 0, 0), alpha=1.0):
    """Nhãn bật ra (k: 0 → 1 lúc hiện), alpha: mờ dần lúc biến mất (không teo nhỏ)."""
    if k <= 0.02 or alpha <= 0.02 or not s:
        return
    size = fit_size(s, int(size * max(0.3, _pop(k))), 620)
    f = F(size)
    bb = f.getbbox(s)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = min(max(xy[0], tw / 2 + 30), W - tw / 2 - 30)
    y = min(max(xy[1], 340), 1560)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)) if alpha < 1 else img
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([x - tw / 2 - 18, y - th / 2 - 14, x + tw / 2 + 18, y + th / 2 + 14], radius=12, fill=col,
                        outline=(0, 0, 0), width=3)
    d.text((x, y), s, font=f, fill=fg, anchor="mm")
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
        img.alpha_composite(lay)


def badge(img, t, b, y=1390):
    k = _ease(t / 0.35)
    if k <= 0 or not b:
        return
    d = ImageDraw.Draw(img)
    x0, x1 = 230, 850
    yy = y + (1 - k) * 40
    a = int(255 * k)
    d.rounded_rectangle([x0, yy, x1, yy + 190], radius=22, fill=(15, 15, 22, int(225 * k)), outline=GOLD + (a,), width=5)
    if b.get("label"):
        text(d, (W / 2, yy + 36), b["label"], fit_size(b["label"], 34, 580), fill=(230, 230, 230, a))
    text(d, (W / 2, yy + 98), b.get("value", ""), fit_size(b.get("value", ""), 72, 580), fill=GOLD + (a,))
    if b.get("note"):
        text(d, (W / 2, yy + 158), b["note"], fit_size(b["note"], 30, 580), fill=(200, 200, 200, a))


def _lerp(a, b, k):
    return a + (b - a) * k


def _ang_lerp(a, b, k):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * k


class Painter:
    def __init__(self, it: dict, dur: float, title: str, lang: str):
        self.it, self.dur, self.title, self.lang = it, max(0.5, dur), title, lang
        sc = it["screen"]
        win = sc["winner"]
        lose = "west" if win == "east" else "east"
        self.names = {"W": (tr(win, lang), sc.get(win) or "", sc.get(f"{win}_kg")),
                      "L": (tr(lose, lang), sc.get(lose) or "", sc.get(f"{lose}_kg"))}
        self.k0, self.k1 = 0.12, 0.72                       # chuyển động trong 12% → 72% thời lượng cảnh

    def prog(self, t):
        return _smooth((t / self.dur - self.k0) / (self.k1 - self.k0))

    def cam(self, t):
        k = _smooth(t / min(1.0, self.dur * 0.3))
        (x0, y0, z0), (x1, y1, z1) = self.it["cam0"], self.it["cam1"]
        return Cam(_lerp(x0, x1, k), _lerp(y0, y1, k), _lerp(z0, z1, k))

    def states(self, t):
        it, p = self.it, self.prog(t)
        w0, w1, l0, l1 = it["w0"], it["w1"], it["l0"], it["l1"]
        w = {"x": _lerp(w0["x"], w1["x"], p), "y": _lerp(w0["y"], w1["y"], p), "a": _ang_lerp(w0["a"], w1["a"], p),
             "fall": 0.0, "fd": 0.0}
        rot = it.get("rot")
        if rot:
            ph = rot["sweep"] * p
            l = {"x": rot["cx"] + rot["rx"] * math.cos(ph) - rot["ry"] * math.sin(ph),
                 "y": rot["cy"] + rot["rx"] * math.sin(ph) + rot["ry"] * math.cos(ph),
                 "a": l0["a"] + (l1["a"] - l0["a"]) * p}
            l["fall"] = _smooth((p - 0.8) / 0.2) if not l0.get("fall") else 1.0
            l["fd"] = math.atan2(l["y"] - rot["cy"], l["x"] - rot["cx"])
            w["a"] = w0["a"] + (w1["a"] - w0["a"]) * p
        else:
            l = {"x": _lerp(l0["x"], l1["x"], p), "y": _lerp(l0["y"], l1["y"], p), "a": _ang_lerp(l0["a"], l1["a"], p),
                 "fall": _lerp(l0.get("fall", 0.0), l1.get("fall", 0.0), _smooth((p - 0.55) / 0.45)), "fd": l1.get("fd", 0.0)}
        return w, l

    def grip_point(self, w, l):
        if not self.it.get("grip") or l["fall"] > 0.3 or _dist(w, l) > self.it["rw"] + self.it["rl"] + 0.12:
            return None
        u = _unit(l, w)
        g = self.it["grip"]
        side = 0.12 if g == "shitate" else 0.3
        pts = {}
        for s in ((-1, 1) if g == "morozashi" else (-1,)):
            pts[s] = (l["x"] + u[0] * self.it["rl"] * 0.5 - u[1] * s * side, l["y"] + u[1] * self.it["rl"] * 0.5 + u[0] * s * side)
        return pts

    def frame(self, t: float) -> Image.Image:
        it, lang = self.it, self.lang
        ph, b = it["phase"], it["bout"]
        img = Image.new("RGBA", (W, H), (22, 20, 28, 255))
        c = self.cam(t)
        draw_dohyo(img, c)
        rw, rl = it["rw"], it["rl"]
        w, l = self.states(t)
        p = self.prog(t)
        note = b.get("note") or ""
        if ph == "ifstraight":                              # bóng mờ: nếu lao thẳng vào nhau
            light_w = (it["kw"] or 0) <= (it["kl"] or 0)
            g = min(1.0, t / max(0.5, self.dur * 0.75))
            fade = 1 - _smooth((t - self.dur * 0.82) / (self.dur * 0.15))
            ya = _lerp(0.85, rw, _smooth(g / 0.2))
            yb = _lerp(-0.85, -rl, _smooth(g / 0.2))
            push = _smooth((g - 0.22) / 0.78) * (RING - 0.4 - rw if light_w else -(RING - 0.4 - rl))
            gw = {"x": 0.0, "y": ya + max(0.0, push) + min(0.0, push), "a": -math.pi / 2}
            gl = {"x": 0.0, "y": yb + max(0.0, push) + min(0.0, push), "a": math.pi / 2}
            draw_rikishi(img, c, gl, rl, COL["L"], alpha=fade)
            draw_rikishi(img, c, gw, rw, COL["W"], alpha=fade)
            tag(img, (W / 2, 470), note or tr("ifstraight", lang), WHITE, min(1, t / 0.3), 38, alpha=fade)
            if g > 0.25 and it["kw"] and it["kl"]:
                k = min(1, (g - 0.25) / 0.2)
                hv, lt = max(it["kw"], it["kl"]), min(it["kw"], it["kl"])
                sgn = 1 if light_w else -1
                p0, p1 = c.P(0, -0.3 * sgn), c.P(0, (0.3 + 1.0 * min(1, (g - 0.25) / 0.5)) * sgn)
                arrow(img, [p0, p1], RED + (255,), 22, k * fade)
                tag(img, (p1[0] + 220, (p0[1] + p1[1]) / 2), tr("ratio", lang).format(r=f"{hv / lt:.1f}"), RED, k, 34, WHITE, fade)
            if g > 0.8:
                tag(img, c.P(0, (RING + 0.3) * (1 if light_w else -1)), tr("edge", lang), WHITE, min(1, (g - 0.8) / 0.1), 34,
                    alpha=fade)
        else:
            grip = self.grip_point(w, l) if ph not in ("intro", "tachiai", "dodge") else None
            if l["fall"] > 0.3:                             # bụi cát
                k = min(1, (l["fall"] - 0.3) / 0.5)
                lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ex, ey = l["x"] + math.cos(l["fd"]) * 0.6, l["y"] + math.sin(l["fd"]) * 0.6
                for i in range(14):
                    a = i * 2.4
                    rr = (0.25 + 0.5 * k) * (0.7 + 0.3 * math.sin(i * 1.7))
                    px, py = c.P(ex + math.cos(a) * rr, ey + math.sin(a) * rr)
                    q = c.k * (0.1 + 0.08 * math.sin(i))
                    ld.ellipse([px - q, py - q, px + q, py + q], fill=(235, 215, 175, int(150 * (1 - 0.6 * k))))
                img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4)))
            draw_rikishi(img, c, l, rl, COL["L"])
            draw_rikishi(img, c, w, rw, COL["W"], grip_pt=grip)
            self.notes(img, c, t, w, l, grip, note)
        self.header(img)
        if b.get("badge") and ph != "summary":
            badge(img, t - self.dur * 0.35, b["badge"])
        if ph == "finish":
            self.stamp(img, t - self.dur * 0.68)
        if ph == "summary":
            self.summary(img, t)
        return img

    def notes(self, img, c, t, w, l, grip, note):
        it, lang, ph = self.it, self.lang, self.it["phase"]
        k = min(1.0, max(0.0, (t - self.dur * 0.25) / 0.35))
        if ph == "intro":
            for key, st, dy in (("W", w, 1), ("L", l, -1)):
                side, name, kg = self.names[key]
                s = " ".join(x for x in (side, name, f"{kg}kg" if kg else "") if x)
                px, py = c.P(st["x"], st["y"])
                col = (110, 150, 255) if key == "W" else (220, 140, 230)
                tag(img, (px, py + dy * 160), s, col, min(1, (t - 0.3 - (0.4 if key == "L" else 0)) / 0.3), 36)
            if note:
                tag(img, (W / 2, 470), note, WHITE, k, 36)
        elif ph == "tachiai":
            if note:
                tag(img, (W / 2, 470), note, WHITE, k, 36)
        elif ph == "dodge":
            w0 = it["w0"]
            arrow(img, [c.P(w0["x"], w0["y"]), c.P(it["w1"]["x"], it["w1"]["y"])], CYAN + (255,), 12, k, 30)
            p0 = c.P(w0["x"], w0["y"])
            tag(img, (p0[0] + 180, p0[1] + 60), note or tr("dodge", lang), CYAN, k, 36)
            if t > self.dur * 0.55:
                k2 = min(1.0, (t - self.dur * 0.55) / 0.35)
                arrow(img, [c.P(l["x"], l["y"] + 0.3), c.P(l["x"], l["y"] + 1.2)], RED + (255,), 16, k2)
                pm = c.P(l["x"], l["y"] + 0.75)
                tag(img, (pm[0] - 220, pm[1]), tr("momentum", lang), RED, k2, 32, WHITE)
        elif ph == "grip" and grip:
            for s, (gx, gy) in grip.items():
                px, py = c.P(gx, gy)
                rr = c.k * 0.2 * (1 + 0.08 * math.sin(t * 6))
                ImageDraw.Draw(img).ellipse([px - rr, py - rr, px + rr, py + rr], outline=GOLD, width=8)
            gx, gy = next(iter(grip.values()))
            px, py = c.P(gx, gy)
            tag(img, (px, py - c.k * 0.6), note or tr(it["grip"], lang), GOLD, k, 36)
        elif ph == "drive":
            u = _unit(it["w0"], it["l0"]) if _dist(it["w0"], it["l0"]) > 0.05 else (0.0, -1.0)
            a0 = it["w0"]
            arrow(img, [c.P(a0["x"] + u[0] * 0.2, a0["y"] + u[1] * 0.2), c.P(a0["x"] + u[0] * 1.5, a0["y"] + u[1] * 1.5)],
                  RED + (255,), 18, k * (1 - _smooth((t - self.dur * 0.85) / 0.3)))
            pm = c.P(a0["x"] + u[0] * 0.9, a0["y"] + u[1] * 0.9)
            tag(img, (pm[0] + 230, pm[1]), note or tr("drive", lang), RED, k, 34, WHITE)
        elif ph in ("throw", "slap", "finish") and it.get("rot") and t < self.dur * 0.9:
            rot = it["rot"]
            kk = min(1.0, t / 0.4) * (1 - _smooth((t - self.dur * 0.8) / 0.3))
            prog = _smooth(t / max(0.5, self.dur * 0.6))
            a0 = math.atan2(rot["ry"], rot["rx"])
            rr = it["rw"] + it["rl"] + 0.35
            pts = [c.P(rot["cx"] + rr * math.cos(a0 + rot["sweep"] * u * prog), rot["cy"] + rr * math.sin(a0 + rot["sweep"] * u * prog))
                   for u in [i / 20 for i in range(21)]]
            arrow(img, pts, GOLD + (255,), 16, kk)
            pc = c.P(rot["cx"], rot["cy"])
            tag(img, (pc[0], pc[1] - c.k * (rr + 0.35)), note or tr("throw", lang), GOLD, kk, 36)
        elif ph in ("slap", "finish") and it["l1"].get("fall") and not it["l0"].get("fall") and not it.get("rot"):
            l0 = it["l0"]
            fd = it["l1"].get("fd", 0.0)
            arrow(img, [c.P(l0["x"], l0["y"]), c.P(l0["x"] + math.cos(fd) * 1.2, l0["y"] + math.sin(fd) * 1.2)], RED + (255,), 16, k)
            pm = c.P(l0["x"] + math.cos(fd) * 0.6, l0["y"] + math.sin(fd) * 0.6)
            tag(img, (pm[0] + 220, pm[1]), note or tr("slap", lang), RED, k, 34, WHITE)
        elif note and ph not in ("summary", "finish"):
            tag(img, (W / 2, 470), note, WHITE, k, 36)

    def header(self, img):
        d = ImageDraw.Draw(img)
        lab = tr("diagram", self.lang)
        f = F(32)
        tw = f.getbbox(lab)[2]
        d.rounded_rectangle([40, 120, 40 + tw + 44, 180], radius=12, fill=(200, 40, 40))
        text(d, (40 + (tw + 44) / 2, 150), lab, 32)
        if self.title:
            text(d, (W / 2, 260), self.title, fit_size(self.title, 54, 1000, True, 6), fill=WHITE, stroke=6, serif=True)

    def stamp(self, img, tt):
        word = self.it["screen"].get("kimarite") or ""
        if tt <= 0 or not word:
            return
        s = max(0.3, _pop(tt / 0.45))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        size = fit_size(word, 100, 820, True)
        bw, bh = max(520, F(size, True).getbbox(word)[2] + 90) * s, 230 * s
        cx = W / 2
        ly = Cam(*self.it["cam1"]).P(self.it["l1"]["x"], self.it["l1"]["y"])[1]
        cy = 1240 if ly < 760 else 560                     # không che người bị đẩy ra ở phía trên
        ld.rounded_rectangle([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], radius=int(18 * s), fill=(255, 250, 240, 240),
                             outline=RED + (255,), width=max(3, int(12 * s)))
        ld.text((cx, cy - 58 * s), tr("kimarite", self.lang), font=F(int(36 * s), True), fill=(90, 70, 60), anchor="mm")
        ld.text((cx, cy + 22 * s), word, font=F(int(size * s), True), fill=RED, anchor="mm")
        img.alpha_composite(lay.rotate(-4, center=(cx, cy), resample=Image.BICUBIC))

    def summary(self, img, t):
        sm = self.it.get("summary") or {}
        pts = sm.get("points") or []
        if not pts:
            return
        k = _ease(t / 0.5)
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(150 * k))))
        d = ImageDraw.Draw(img)
        y0 = 520 + (1 - k) * 40
        hgt = 230 + 160 * len(pts)
        d.rounded_rectangle([90, y0, W - 90, y0 + hgt], radius=30, fill=(18, 18, 26, int(235 * k)), outline=GOLD + (int(255 * k),), width=5)
        title = sm.get("title") or ""
        text(d, (W / 2, y0 + 80), title, fit_size(title, 56, 820, True), fill=GOLD + (int(255 * k),), serif=True)
        step = min(1.4, max(0.5, (self.dur - 2.5) / max(1, len(pts))))
        for i, pnt in enumerate(pts):
            ki = _ease((t - 0.8 - i * step) / 0.4)
            if ki <= 0:
                continue
            yy = y0 + 190 + i * 160
            hl = i == 0 and t > 0.8 + len(pts) * step + 0.5
            if hl:
                d.rounded_rectangle([130, yy - 60, W - 130, yy + 70], radius=18, outline=GOLD, width=5)
            d.ellipse([160, yy - 34, 228, yy + 34], fill=GOLD if hl else (240, 240, 240))
            text(d, (194, yy), str(i + 1), 40, fill=(0, 0, 0))
            lab, val = str(pnt.get("label") or ""), str(pnt.get("value") or "")
            text(d, (262, yy - 14), lab, fit_size(lab, 50, 640), fill=(255, 255, 255, int(255 * ki)), anchor="lm")
            if val:
                text(d, (264, yy + 38), val, fit_size(val, 30, 640), fill=(190, 190, 190, int(255 * ki)), anchor="lm")


def bout_part(it: dict, dur: float, out: Path, title: str, lang: str, venc=None) -> None:
    """Dựng 1 cảnh võ đài thành file video (cùng chuẩn với các mảnh khác để nối thẳng)."""
    from .config import ffmpeg_bin
    pa = Painter(it, dur, title, lang)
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
    proc.stderr.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg lỗi (võ đài):\n" + err[-800:])
