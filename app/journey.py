"""🗺️ Bố cục "Bản đồ hành trình": bản đồ thật (Natural Earth, public domain – app/data/world_50m.json),
camera bay theo từng chặng, đường bay vàng phát sáng, bộ đếm km, thẻ ảnh thật ở mỗi điểm dừng, cờ quốc gia.

Cảnh có "map_place" + "map_lat" + "map_lon" = 1 điểm dừng trên bản đồ (cảnh đầu tiên có điểm = quê nhà).
Cảnh có "map_all" = thu nhỏ thấy cả hành trình + tổng km (thường là cảnh cuối).
Cảnh không có 2 thứ trên = ảnh / video thật toàn màn hình (mở đầu, cú ngoặt, cao trào).
Số km do tool tự tính (đường tròn lớn), không lấy số của AI.
"""
import functools
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONTS, FPS, H, LIBRARY, W

DATA = Path(__file__).parent / "data" / "world_50m.json"
MAP_TOP, MAP_BOT = 300, 1480          # vùng bản đồ; trên = tiêu đề + km, dưới = phụ đề
MID = (MAP_TOP + MAP_BOT) / 2
MAPH = MAP_BOT - MAP_TOP
SUB_Y = 1640                           # phụ đề của bố cục này (dưới bản đồ)
WORDS = {"ja": ("移動距離", "合計"), "ko": ("이동 거리", "총"), "de": ("Strecke", "Gesamt"),
         "fr": ("Distance", "Total"), "en": ("Distance", "Total"), "en_gb": ("Distance", "Total")}
GOLD, WHITE = (255, 210, 70), (255, 255, 255)


# ------------------------------------------------------------------ dữ liệu
def merc(lat: float) -> float:
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


@functools.lru_cache(maxsize=1)
def world() -> list:
    """[(iso, [(x, y)...], (x0, x1, y0, y1))] x = kinh độ, y = vĩ độ Mercator (độ)."""
    d = json.loads(DATA.read_text(encoding="utf-8"))
    out = []
    for iso, rings in d["countries"]:
        for ring in rings:
            pts = [(lo, merc(la)) for lo, la in ring]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            out.append((iso, pts, (min(xs), max(xs), min(ys), max(ys)), ring))
    return out


def country_at(lon: float, lat: float) -> str:
    """Mã nước (ISO 2 chữ) chứa điểm; không thuộc nước nào (biển) → ""."""
    lon = (lon + 180) % 360 - 180
    for iso, _pts, _bb, ring in world():
        xs = [p[0] for p in ring]
        if not (min(xs) <= lon <= max(xs)):
            continue
        inside = False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / ((y2 - y1) or 1e-9) + x1:
                inside = not inside
        if inside:
            return iso
    return ""


def km_between(a: tuple, b: tuple) -> float:
    """Khoảng cách đường tròn lớn (km) giữa (lon, lat) a và b."""
    lo1, la1, lo2, la2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(h)))


def stop_of(s: dict) -> dict | None:
    """Điểm dừng của cảnh (hoặc None). Tọa độ sai / thiếu → None (cảnh thành ảnh toàn màn hình)."""
    try:
        lat, lon = float(s.get("map_lat")), float(s.get("map_lon"))
    except (TypeError, ValueError):
        return None
    if not (-85 <= lat <= 85 and -180 <= lon <= 360) or not str(s.get("map_place") or "").strip():
        return None
    return {"name": str(s["map_place"]).strip()[:16], "info": str(s.get("map_info") or "").strip()[:60],
            "lon": lon if lon <= 180 else lon - 360, "lat": lat}


def clean_scene(s: dict) -> dict:
    """Chuẩn hóa các trường bản đồ AI viết (số thành số, tọa độ sai → bỏ điểm)."""
    for k in ("map_place", "map_info"):
        if k in s:
            s[k] = str(s[k] or "").strip()
            if not s[k]:
                s.pop(k)
    for k in ("map_lat", "map_lon"):
        if k in s:
            try:
                s[k] = round(float(s[k]), 4)
            except (TypeError, ValueError):
                s.pop(k)
    if s.get("map_all") in (True, "true", "True", 1, "1"):
        s["map_all"] = True
        for k in ("map_place", "map_lat", "map_lon", "map_info"):
            s.pop(k, None)
    else:
        s.pop("map_all", None)
    if s.get("map_place") and not stop_of(s):
        for k in ("map_place", "map_lat", "map_lon", "map_info"):
            s.pop(k, None)
    return s


def is_map(s: dict) -> bool:
    return bool(stop_of(s) or s.get("map_all"))


# ------------------------------------------------------------------ kế hoạch camera / đường bay cho từng cảnh
def _fit(pts: list[tuple]) -> tuple:
    """Camera (tâm x, tâm y Mercator, bề ngang theo độ) vừa khung cho các điểm (x, y)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w = max(12.0, (max(xs) - min(xs)) / 0.6, (max(ys) - min(ys)) * W / (0.55 * MAPH))
    return ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2 - 0.06 * w * MAPH / W, min(w, 330.0))


def plan(scenes: list[dict]) -> list[dict | None]:
    """Mỗi cảnh: None (ảnh toàn màn hình) hoặc kế hoạch vẽ bản đồ cho cảnh đó."""
    out, stops, routes, flags = [], [], [], []
    cam, km = None, 0.0
    for s in scenes:
        st = stop_of(s)
        if not st and not s.get("map_all"):
            out.append(None)
            continue
        if not st and not stops:
            out.append(None)            # "cả hành trình" mà chưa có điểm nào → ảnh thường
            continue
        item = {"stops": [dict(x) for x in stops], "routes": list(routes), "km0": km, "flags0": list(flags)}
        if st:
            x = st["lon"]
            if stops:                                  # đi đường ngắn nhất (qua Thái Bình Dương nếu gần hơn)
                px = stops[-1]["x"]
                while x - px > 180:
                    x -= 360
                while x - px < -180:
                    x += 360
            st.update(x=x, y=merc(st["lat"]), iso=country_at(st["lon"], st["lat"]))
            prev = stops[-1] if stops else None
            if prev is None:
                kind, c0 = "start", (x, st["y"] - 0.06 * 10 * MAPH / W, 10.0)
                c1 = (x, c0[1], 8.0)
            elif km_between((prev["lon"], prev["lat"]), (st["lon"], st["lat"])) < 30:
                kind, c0 = "hold", cam
                c1 = (cam[0] * 0.7 + x * 0.3, cam[1] * 0.7 + st["y"] * 0.3, cam[2] * 0.85)
            else:
                kind, c0 = "move", cam
                c1 = _fit([(prev["x"], prev["y"]), (x, st["y"])])
                km += km_between((prev["lon"], prev["lat"]), (st["lon"], st["lat"]))
                routes.append(((prev["x"], prev["y"]), (x, st["y"])))
            if kind != "hold":
                stops.append(st)
            if st["iso"] and (not flags or flags[-1] != st["iso"]):
                flags.append(st["iso"])
            item.update(kind=kind, stop=st, prev=prev)
        else:
            c0, kind = cam, "all"
            c1 = _fit([(p["x"], p["y"]) for p in stops])
            c1 = (c1[0], c1[1], c1[2] * 1.1)
            item.update(kind="all", stop=None, prev=None)
        cam = c1
        item.update(cam0=c0, cam1=c1, km1=km, flags1=list(flags), route=routes[-1] if kind == "move" else None)
        out.append(item)
    total = km
    for it in out:
        if it:
            it["total"] = total
    return out


# ------------------------------------------------------------------ vẽ
@functools.lru_cache(maxsize=16)
def F(size: int):
    for name in ("NotoSansCJKjp-Black.otf", "NotoSansCJK-Black.ttc", "Montserrat-Black.ttf"):
        if (FONTS / name).exists():
            return ImageFont.truetype(str(FONTS / name), size)
    return ImageFont.load_default()


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return (1 - (1 - t) ** 3) * (1 + 0.12 * math.sin(t * math.pi))


def text(d, xy, s, size, fill=WHITE, anchor="mm", stroke=0):
    d.text(xy, s, font=F(size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def fit_px(s: str, px: int, maxw: int) -> int:
    while px > 20 and F(px).getlength(s) > maxw:
        px -= 2
    return px


@functools.lru_cache(maxsize=1)
def ocean() -> Image.Image:
    g = Image.new("RGBA", (1, H))
    for y in range(H):
        k = y / H
        g.putpixel((0, y), (int(8 - 4 * k), int(22 - 12 * k), int(48 - 22 * k), 255))
    im = g.resize((W, H))
    d = ImageDraw.Draw(im)
    for y in range(MAP_TOP):              # dải tiêu đề tối phía trên, mờ dần xuống bản đồ
        a = 255 if y < MAP_TOP - 110 else int(255 * (MAP_TOP - y) / 110)
        d.line([(0, y), (W, y)], fill=(5, 12, 28, a))
    return im


def _shade() -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(MAP_TOP - 110, MAP_TOP):
        d.line([(0, y), (W, y)], fill=(5, 12, 28, int(255 * (MAP_TOP - y) / 110)))
    d.rectangle([0, 0, W, MAP_TOP - 110], fill=(5, 12, 28, 255))
    for y in range(MAP_BOT - 40, H):
        d.line([(0, y), (W, y)], fill=(5, 12, 28, int(255 * min(1, (y - MAP_BOT + 40) / 150))))
    return im


SHADE = None


def _arc(p0, p1, n=70):
    (x0, y0), (x1, y1) = p0, p1
    dd = math.hypot(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + dd * (0.05 if dd < 8 else 0.2)
    return [((1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx + u ** 2 * x1, (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u ** 2 * y1)
            for u in (k / n for k in range(n + 1))]


@functools.lru_cache(maxsize=64)
def flag_image(iso: str) -> Image.Image | None:
    """Cờ quốc gia (flagcdn.com, cờ là tài sản công cộng) – tải 1 lần, lưu library/flags. Không tải được → None."""
    if not iso or len(iso) != 2 or not iso.isalpha():
        return None
    f = LIBRARY / "flags" / f"{iso.lower()}.png"
    if not f.exists():
        try:
            import urllib.request
            req = urllib.request.Request(f"https://flagcdn.com/w160/{iso.lower()}.png",
                                         headers={"User-Agent": "Mozilla/5.0 shorts-maker"})
            data = urllib.request.urlopen(req, timeout=5).read()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        except Exception:  # noqa: BLE001
            return None
    try:
        im = Image.open(f).convert("RGBA")
    except Exception:  # noqa: BLE001
        return None
    h = 70
    im = im.resize((max(1, round(im.width * h / im.height)), h))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(255, 255, 255), width=3)
    return im


def card_image(src: Path | None) -> Image.Image | None:
    """Thẻ ảnh kiểu ảnh in (viền trắng, nghiêng nhẹ) từ ảnh thật của cảnh."""
    if not src or not Path(src).exists():
        return None
    try:
        im = Image.open(src).convert("RGB")
    except Exception:  # noqa: BLE001
        return None
    cw, ch = 340, 420
    sc = max(cw / im.width, ch / im.height)
    im = im.resize((max(cw, round(im.width * sc)), max(ch, round(im.height * sc))))
    try:
        from .render import smart_offset
        x, y = smart_offset(im, cw, ch)
    except Exception:  # noqa: BLE001
        x, y = (im.width - cw) // 2, 0
    im = im.crop((x, y, x + cw, y + ch))
    c = Image.new("RGBA", (cw + 24, ch + 24), (255, 255, 255, 255))
    c.paste(im, (12, 12))
    return c.rotate(-4, expand=True, resample=Image.BICUBIC)


class Painter:
    def __init__(self, it: dict, dur: float, title: str, lang: str, card=None, prev_card=None):
        global SHADE
        self.it, self.D, self.title, self.lang = it, dur, title, lang
        self.card, self.prev_card = card, prev_card
        self.kind = it["kind"]
        self.move_t = (0.25, max(0.9, min(4.0, dur * 0.75)))          # đường bay vẽ trong khoảng này
        self.arrive = self.move_t[1] if self.kind == "move" else 0.25
        self.flags = {iso: flag_image(iso) for iso in it["flags1"]}
        hi = {s.get("iso") for s in it["stops"]} | ({it["stop"].get("iso")} if it.get("stop") else set())
        self.hi = {x for x in hi if x}
        if SHADE is None:
            SHADE = _shade()
        self._base = (None, None)        # camera đứng yên → dùng lại lớp bản đồ + đường bay đã vẽ

    def cam(self, t):
        c0, c1 = self.it["cam0"], self.it["cam1"]
        dur = self.move_t[1] if self.kind == "move" else min(self.D, 2.5) if self.kind == "all" else self.D
        u = ease(t / max(0.1, dur))
        if self.kind in ("start", "hold"):
            u = t / max(0.1, self.D)            # chậm đều (phóng nhẹ vào điểm)
        lw = math.exp(math.log(c0[2]) + (math.log(c1[2]) - math.log(c0[2])) * u)
        return c0[0] + (c1[0] - c0[0]) * u, c0[1] + (c1[1] - c0[1]) * u, lw

    def frame(self, t: float) -> Image.Image:
        it = self.it
        cx, cy, w = self.cam(t)
        s = W / w

        def P(x, y):
            return (W / 2 + (x - cx) * s, MID - (y - cy) * s)
        u = ease((t - self.move_t[0]) / (self.move_t[1] - self.move_t[0])) if it.get("route") else 1.0
        key = (round(cx, 4), round(cy, 4), round(w, 4), round(u, 3))
        if self._base[0] == key:
            img = self._base[1].copy()
        else:
            img = self._map(P, cx, cy, w, s, u)
            self._base = (key, img.copy())
        return self._over(img, t, P)

    def _map(self, P, cx, cy, w, s, u) -> Image.Image:
        it = self.it
        img = ocean().copy()
        land = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(land)
        hx = w / 2 + 2
        hy = H / s / 2 + 2
        cur = (it.get("stop") or {}).get("iso")
        for off in (-360, 0, 360):
            if cx - hx > 180 + off or cx + hx < -180 + off:
                continue
            for iso, pts, (a, b, c, e), _r in world():
                if b + off < cx - hx or a + off > cx + hx or e < cy - hy or c > cy + hy:
                    continue
                q = [P(x + off, y) for x, y in pts]
                on = iso in self.hi
                fill = (52, 104, 108, 255) if iso == cur else (40, 84, 90, 255) if on else (28, 52, 62, 255)
                d.polygon(q, fill=fill, outline=(96, 170, 170, 255) if on else (52, 86, 98, 255))
        small = land.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(3)).resize((W, H))
        img.alpha_composite(small.point(lambda v: v // 3))
        img.alpha_composite(land)
        # đường bay
        route = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rd = ImageDraw.Draw(route)
        for p0, p1 in it["routes"]:
            rd.line([P(*p) for p in _arc(p0, p1)], fill=(255, 200, 60, 200), width=7, joint="curve")
        head = None
        if it.get("route"):
            pts = _arc(*it["route"])
            k = max(2, int(len(pts) * u))
            if u > 0:
                q = [P(*p) for p in pts[:k]]
                rd.line(q, fill=(255, 200, 60, 255), width=9, joint="curve")
                if u < 1:
                    head = (q[-1], q[-2])
        img.alpha_composite(route.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(3)).resize((W, H)))
        img.alpha_composite(route)
        dd = ImageDraw.Draw(img)
        if head:
            (hx2, hy2), (px, py) = head
            ang = math.atan2(hy2 - py, hx2 - px)
            dd.polygon([(hx2 + 34 * math.cos(ang), hy2 + 34 * math.sin(ang)),
                        (hx2 + 20 * math.cos(ang + 2.5), hy2 + 20 * math.sin(ang + 2.5)),
                        (hx2 + 20 * math.cos(ang - 2.5), hy2 + 20 * math.sin(ang - 2.5))], fill=WHITE)
        return img

    def _over(self, img, t, P) -> Image.Image:
        it = self.it
        dd = ImageDraw.Draw(img)
        # điểm cũ: chấm nhỏ + tên
        st = it.get("stop")
        cur_xy = P(st["x"], st["y"]) if st else None
        named = []
        for o in it["stops"]:
            x, y = P(o["x"], o["y"])
            dd.ellipse([x - 14, y - 14, x + 14, y + 14], fill=(255, 80, 80), outline=WHITE, width=4)
            if any(math.hypot(x - a, y - b) < 70 for a, b in named + ([cur_xy] if cur_xy else [])):
                continue
            if MAP_TOP < y < MAP_BOT and 0 < x < W:
                text(dd, (x + 24, y), o["name"], 34, fill=(255, 225, 150), anchor="lm", stroke=4)
                named.append((x, y))
        # điểm hiện tại
        box = None
        if st:
            a = pop((t - self.arrive) / 0.35)
            x, y = cur_xy
            if t >= self.arrive:
                ring = ((t - self.arrive) % 1.4) / 1.4
                rr = 26 + 50 * ring
                dd.ellipse([x - rr, y - rr, x + rr, y + rr], outline=(255, 90, 90, int(200 * (1 - ring))), width=5)
            r = int(22 * a)
            if r > 0:
                dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 80, 80), outline=WHITE, width=5)
            if a > 0.3:
                box = self._info(dd, x, y, st)
        self._card(img, t, box)
        self._flags(img, t)
        # tiêu đề + km
        img.alpha_composite(SHADE)
        dd = ImageDraw.Draw(img)
        if self.title:
            text(dd, (W // 2, 160), self.title, fit_px(self.title, 68, 980), fill=GOLD, stroke=6)
        word, tot = WORDS.get(self.lang, WORDS["en"])
        km = it["km0"] + (it["km1"] - it["km0"]) * ease((t - self.move_t[0]) / (self.move_t[1] - self.move_t[0]))
        if it["km1"] > 0:
            text(dd, (W // 2, 248), f"{word} {int(km):,} km", 42, fill=(205, 222, 236), stroke=4)
        if self.kind == "all":
            a = pop((t - 0.4) / 0.5)
            if a > 0.05:
                s2 = f"{tot} {int(it['total']):,} km"
                px = fit_px(s2, int(110 * a), 760)
                dd.rounded_rectangle([140, 1100, W - 140, 1330], radius=40, fill=(0, 0, 0, 205), outline=GOLD, width=4)
                text(dd, (W // 2, 1215), s2, px, fill=GOLD, stroke=8)
        return img

    def _info(self, dd, x, y, st):
        lines = [x2 for x2 in st["info"].replace("\\n", "\n").replace("/", "\n").split("\n") if x2.strip()][:2]
        bw = max(F(50).getlength(st["name"]), *(F(36).getlength(ln) for ln in lines or [""])) + 52
        bw = int(min(560, max(260, bw)))
        bh = 84 + 50 * len(lines)
        bx = x - bw - 44 if x > W * 0.55 else x + 44
        bx = max(30, min(W - bw - 30, bx))
        by = max(MAP_TOP + 10, min(MAP_BOT - bh - 10, y - bh / 2))
        dd.rounded_rectangle([bx, by, bx + bw, by + bh], radius=24, fill=(0, 0, 0, 205), outline=GOLD, width=3)
        text(dd, (bx + 24, by + 44), st["name"], fit_px(st["name"], 50, bw - 40), fill=GOLD, anchor="lm")
        for k, ln in enumerate(lines):
            text(dd, (bx + 24, by + 100 + 48 * k), ln, fit_px(ln, 36, bw - 40), fill=WHITE, anchor="lm")
        return (bx, by, bx + bw, by + bh)

    def _card(self, img, t, box):
        cur = self.card if (self.card is not None and t >= self.arrive - 0.15) else self.prev_card
        if cur is None:
            return
        a = pop((t - self.arrive + 0.15) / 0.4) if cur is self.card and self.card is not self.prev_card else 1.0
        if a <= 0.02:
            return
        c = cur.resize((max(1, int(cur.width * a * 0.9)), max(1, int(cur.height * a * 0.9))))
        x, y = 44, MAP_TOP + 40
        st = self.it.get("stop")
        if box and box[0] < x + c.width + 10 and box[1] < y + c.height:
            x = W - 44 - c.width                       # hộp chữ ở góc trái trên → thẻ ảnh sang phải
            y = MAP_TOP + 120
        elif st and not box:
            pass
        sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
        sh.putalpha(c.getchannel("A").point(lambda v: v // 2))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)), (x + 12, y + 18))
        img.alpha_composite(c, (x + int(150 * (1 - a)), y + int(180 * (1 - a))))

    def _flags(self, img, t):
        isos = list(self.it["flags1"])
        new = len(isos) > len(self.it["flags0"])
        x = W - 40
        dd = ImageDraw.Draw(img)
        for i, iso in reversed(list(enumerate(isos[-4:]))):
            f = self.flags.get(iso)
            if f is None:
                continue
            last = i == len(isos[-4:]) - 1 and new
            a = pop((t - self.arrive) / 0.4) if last else 1.0
            if a <= 0.05:
                x -= f.width + 56
                continue
            ff = f.resize((max(1, int(f.width * a)), max(1, int(f.height * a))))
            img.alpha_composite(ff, (x - f.width + (f.width - ff.width) // 2, 318 + (f.height - ff.height) // 2))
            x -= f.width
            if i > 0:
                text(dd, (x - 28, 318 + f.height // 2), "→", 40, fill=GOLD, stroke=4)
            x -= 56


def map_part(it: dict, dur: float, out: Path, title: str, lang: str, card=None, prev_card=None, venc=None) -> None:
    """Dựng 1 cảnh bản đồ thành file video (cùng chuẩn với các mảnh khác để nối thẳng)."""
    from .config import ffmpeg_bin
    pa = Painter(it, dur, title, lang, card, prev_card)
    n = max(2, round(dur * FPS))
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-frames:v", str(n), "-r", str(FPS), *(venc or ["-c:v", "libx264", "-pix_fmt", "yuv420p"]),
           "-an", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(n):
            proc.stdin.write(pa.frame(i / FPS).convert("RGB").tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg lỗi (bản đồ):\n" + err[-800:])
