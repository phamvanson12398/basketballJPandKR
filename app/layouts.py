"""Bố cục (layout) theo thể loại — phần chữ, khối màu và hiệu ứng chuyển động đều vẽ bằng ASS.

  sports    – bố cục gốc (nền trắng, sub đen trên/dưới khung) — GIỮ NGUYÊN, vẽ trong render.build_ass
  news      – nền navy, dải đỏ NEWS + 速報, ô tiêu đề trắng, hộp phụ đề trắng
  ranking   – nền đen, tiêu đề TOP vàng, màn "第N位" nảy ra → huy hiệu vàng/bạc/đồng, dải tên vàng
  biography – nền kem, ảnh viền trắng rơi vào khung, năm chạy số, chương gõ chữ, dòng thời gian
  general   – nền trắng, câu hỏi có vệt bút dạ vàng quét, hộp phụ đề tối

Kích thước chữ: ASS size ≈ 1.45 × cỡ chữ thật (px) với font Noto CJK.
"""
from . import languages as LG
import re

from . import markup as MK
from pathlib import Path

from .config import FONTS, H, W, layout as frame_layout, load_settings

LAYOUTS = ["sports", "news", "ranking", "biography", "general", "korea", "fullscreen", "fullscreen_plain", "drama", "journey", "tactics", "analysis", "dohyo"]
K = 1.45          # đổi cỡ chữ px → cỡ ASS
FPS_FLASH = 0.12  # chớp chuyển cảnh (giây)

# màu ASS (&HBBGGRR&)
WHITE, BLACK = "&HFFFFFF&", "&H000000&"
NAVY, RED = "&H3A1F0B&", "&H3D26D7&"
YELLOW, SILVER, BRONZE, STEEL = "&H15CCFA&", "&HC0C0C0&", "&H327FCD&", "&HB8A394&"
CREAM, BROWN, BROWN2, TAN, INK, FADED = "&HDFECF4&", "&H2A2F3B&", "&H345E8B&", "&H6889B0&", "&H171A1F&", "&H7C93A8&"
HL_RED, MARKER, DARKBOX = "&H2626DC&", "&H47E0FD&", "&H271811&"


def resolve(p: dict) -> str:
    lay = p.get("layout") or "auto"
    if lay in LAYOUTS:
        return lay
    g = p.get("genre") or "sports"
    # ⚡ sự cố / kịch tính trên sân → bố cục "drama" (theo video mẫu 資格なき審判を懲らしめたMLB捕手の復讐劇)
    if g in ("sports", "biography"):
        from .script_gen import STORY_TYPES_BY_SPORT, story_type
        if p.get("sport") in STORY_TYPES_BY_SPORT and story_type(p) == "incident":
            return "drama"
    # 🇩🇪 video tiếng Đức → toàn màn hình, sub giữa, không thẻ tiêu đề (kiểu TikTok Đức; tin tức / xếp hạng giữ bố cục riêng)
    if p.get("lang") == "de" and g not in ("news", "ranking"):
        return "fullscreen_plain"
    # boxing dùng bố cục bóng chày như các môn khác; bố cục toàn màn hình chỉ khi chọn tay ở ô 🎨 Bố cục
    # video thể thao tiếng Hàn → bố cục kiểu Shorts Hàn (idol / K-pop vẫn giữ nền trắng)
    if g == "sports" and p.get("lang") == "ko" and p.get("sport") not in ("idol", "kpop"):
        return "korea"
    return g if g in LAYOUTS else "sports"


def blur_bg(p: dict, lay: str) -> bool:
    """🌫️ Nền mờ (ô Nền): chỉ cho bố cục bóng chày (và sumo / bóng đá / đua ngựa trên bố cục đó); lịch sử giữ nền trắng."""
    return p.get("bg") == "blur" and lay == "sports" and sport_variant(p, lay) != "history"


def sport_variant(p: dict, lay: str) -> str | None:
    """Bố cục bóng chày + nhãn riêng của môn: chỉ cho sumo / bóng đá."""
    if lay == "sports" and p.get("sport") in ("sumo", "soccer", "horse"):
        return p["sport"]
    if lay in ("sports", "general") and (p.get("genre") == "history" or p.get("sport") == "history"):
        return "history"   # lịch sử: nền trắng, ảnh lớn giữa, 1 dòng sub ngắn ở dưới (theo video mẫu)
    return None


LIGHT_FIELDS = ("idol", "kpop")   # lĩnh vực luôn dùng nền trắng (idol Nhật, K-pop)
LIGHT_PANEL = "&HF6F4F3&"          # xám rất nhạt (#f3f4f6) cho ô tiêu đề / hộp phụ đề trên nền trắng


def is_light(p: dict) -> bool:
    return p.get("sport") in LIGHT_FIELDS


# bố cục lịch sử (đo từ video mẫu 島流し 1080×1920): nền trắng, ảnh 1080×824 từ y=348,
# KHÔNG có sub trên khung, mỗi lần chỉ 1 cụm sub ngắn (1–2 dòng) chữ đen đậm ngay dưới khung
HISTORY = {"media_y": 348, "media_h": 824, "sub_top": 0, "sub_bottom": 1222,
           "size": 98, "big": 120, "pitch": 0.72, "below_only": True, "wrap": 12}
SUB_STYLES = {}   # điền ở dưới (sau HORSE)

# bố cục đua ngựa (đo từ video mẫu 1080×1920)
HORSE = {"media_y": 490, "media_h": 724, "sub_top": 442, "sub_bottom": 1257,
         "size": 111, "big": 144, "pitch": 0.88}
SUB_STYLES.update(horse=HORSE, history=HISTORY)


def geometry(name: str, sport: str | None = None, light: bool = False) -> dict:
    """Màu nền + vị trí khung ảnh/video cho từng bố cục (dùng chung chiều cao khung trong Cài đặt).
    light=True: idol / K-pop → mọi bố cục đều nền trắng."""
    L = frame_layout()
    my, mh = L["media_y"], L["media_h"]
    g = {"bg": "white", "x": 0, "y": my, "w": W, "h": mh, "frame": 0, "drop": False,
         "frame_color": "white", "light": light}
    if sport == "sumo":
        g["bg"] = "0xf4efe4"     # màu giấy washi
    if sport == "history":
        # ảnh đứng yên (video mẫu không zoom/lia) · hình minh họa nền trắng (いらすとや, bản đồ) hiện trọn, nằm giữa
        g.update(bg="white", y=HISTORY["media_y"], h=HISTORY["media_h"], still=True, illust_fit=True)
    if sport == "horse":
        # theo video đua ngựa mẫu: nền trắng, khung kín ngang từ y=490, cao 724
        g.update(bg="white", y=HORSE["media_y"], h=HORSE["media_h"])
    if name == "news":
        g["bg"] = "0x0b1f3a"
    elif name == "ranking":
        g["bg"] = "0x0f0f12"
    elif name == "biography":
        # ảnh nhỏ lại, viền trắng 20px như ảnh in, rơi nhẹ + nghiêng khi vào cảnh
        g.update(bg="0xf4ecdf", x=60, y=my + 20, w=960, h=mh - 40, frame=20, drop=True)
    if name == "drama":
        # đo từ video mẫu (1080×1920): nền kem #EAE8C7, khung video 1080×810 từ y=605
        g.update(bg="0xEAE8C7", x=0, y=DR_MEDIA_Y, w=W, h=DR_MEDIA_H)
    if name in ("fullscreen", "fullscreen_plain", "journey", "tactics", "analysis", "dohyo"):
        # kiểu Shorts Nhật (video mẫu 井上尚弥): ảnh / video phủ KÍN màn hình dọc
        g.update(bg="black", x=0, y=0, w=W, h=H)
    if name == "korea":
        # khung ảnh lớn gần vuông giữa màn hình (theo video mẫu Hàn)
        hk = max(700, min(1500, int(load_settings().get("media_height_korea") or 1140))) // 2 * 2
        g.update(bg="black", x=0, y=950 - hk // 2, w=W, h=hk)   # giữa màn hình, chiều cao chỉnh trong Cài đặt
    if light:
        g["bg"] = "white"
        if g["frame"]:
            g["frame_color"] = "0xe5e7eb"   # viền ảnh xám nhạt để vẫn thấy khung trên nền trắng
    return g


# ------------------------------------------------------------------ tiện ích ASS
def t(sec: float) -> str:
    cs = int(round(max(0.0, sec) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def esc(s: str) -> str:
    return str(s).replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\n", " ")


def rect(w, h):
    return f"m 0 0 l {w:.0f} 0 l {w:.0f} {h:.0f} l 0 {h:.0f}"


def rrect(w, h, r):
    k = r * 0.55
    return (f"m {r} 0 l {w - r} 0 b {w - r + k} 0 {w} {r - k} {w} {r} l {w} {h - r} "
            f"b {w} {h - r + k} {w - r + k} {h} {w - r} {h} l {r} {h} b {r - k} {h} 0 {h - r + k} 0 {h - r} "
            f"l 0 {r} b 0 {r - k} {r - k} 0 {r} 0")


def circle(d):
    r, k = d / 2, d / 2 * 0.55
    return (f"m {r} 0 b {r + k} 0 {d} {r - k} {d} {r} b {d} {r + k} {r + k} {d} {r} {d} "
            f"b {r - k} {d} 0 {r + k} 0 {r} b 0 {r - k} {r - k} 0 {r} 0")


def text_width(s: str, px: float) -> float:
    w = 0.0
    for ch in str(s):
        w += px * (0.32 if ch == " " else 0.58 if ord(ch) < 0x2E80 else 1.0)
    return w


def fit(s: str, px: float, maxw: float = 1000) -> str:
    """Thu hẹp chữ theo chiều ngang nếu dòng quá dài (không tràn màn hình)."""
    w = text_width(s, px)
    return f"\\fscx{max(55, int(100 * maxw / w))}" if w > maxw else ""


class Ev:
    def __init__(self):
        self.rows = []

    def add(self, a, b, tags, text="", layer=0):
        if b - a > 0.01:
            self.rows.append(f"Dialogue: {layer},{t(a)},{t(b)},D,,0,0,0,,{{{tags}}}{text}")

    @staticmethod
    def _pos(x, y, extra):
        # \\pos và \\move không dùng chung được (libass chỉ lấy cái đứng trước) → có \\move thì bỏ \\pos
        return "" if "\\move" in extra else f"\\pos({x:.0f},{y:.0f})"

    def text(self, a, b, x, y, s, px, color, an=8, layer=5, extra="", maxw=1000):
        self.add(a, b, f"\\an{an}{self._pos(x, y, extra)}\\fs{px * K:.0f}\\c{color}{fit(s, px, maxw)}{extra}",
                 esc(s), layer)

    def shape(self, a, b, x, y, path, color, layer=1, extra="", an=7):
        self.add(a, b, f"\\an{an}{self._pos(x, y, extra)}\\p1\\c{color}{extra}", path, layer)

    def pop_text(self, a, b, x, y, s, px, color, layer=6, maxw=1000):
        """Chữ bật ra: 70% → 108% → 100%."""
        self.text(a, b, x, y, s, px, color, layer=layer, maxw=maxw,
                  extra="\\fscy70\\alpha&HFF&\\t(0,120,\\fscy108\\alpha&H00&)\\t(120,200,\\fscy100)")


HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: D,{font},80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


# ------------------------------------------------------------------ phụ đề (chung cho bố cục mới)
def fit_lines(chunk: str, korean: bool, maxlen: int) -> list[str]:
    """Gộp các dòng ngắn lại cho vừa chiều ngang (phụ đề bố cục mới rộng hơn bố cục gốc)."""
    sep = " " if korean else ""
    parts = [x.strip() for x in chunk.split("\n") if x.strip()] or [chunk]
    out = []
    for ln in parts:
        if out and len(out[-1]) + len(sep) + len(ln) <= maxlen:
            out[-1] = out[-1] + sep + ln
        else:
            out.append(ln)
    if len(out) > 2:
        # tối đa 2 dòng: chia đôi tại chỗ ngắt dòng gần giữa nhất (dòng dài sẽ được thu hẹp chữ)
        best = min(range(1, len(parts)),
                   key=lambda i: max(len(sep.join(parts[:i])), len(sep.join(parts[i:]))))
        out = [sep.join(parts[:best]), sep.join(parts[best:])]
    return out


def chunk_timing(scene: dict, t0: float):
    chunks = [MK.strip(c).strip() for c in scene.get("chunks", []) if MK.strip(c).strip()]   # bố cục khác: bỏ ký hiệu nhấn mạnh
    speech = max(0.3, float(scene["duration"]) - 0.18)
    weights = [max(1, len(c.replace("\n", "").replace(" ", ""))) for c in chunks]
    tot = sum(weights) or 1
    acc, out = t0, []
    for i, (c, wgt) in enumerate(zip(chunks, weights)):
        d = speech * wgt / tot
        end = acc + d if i < len(chunks) - 1 else t0 + float(scene["duration"])
        out.append((c, acc, end))
        acc += d
    return out


def captions(e: Ev, scenes, starts, y0, color, box=None, px=72):
    """Mỗi lần hiện 1 chunk dưới khung, chữ bật ra. box = màu hộp nền (None = không hộp)."""
    lh = px * 1.18
    for sc, st in zip(scenes, starts):
        korean = bool(re.search(r"[가-힣]", "".join(sc.get("chunks", []))))
        for chunk, a, b in chunk_timing(sc, st):
            lines = fit_lines(chunk, korean, 15 if korean else 12)
            if box:
                hgt = len(lines) * lh + 44
                e.shape(a, b, 60, y0, rrect(960, hgt, 22), box, layer=3, extra="\\fad(80,0)")
            for k, ln in enumerate(lines):
                e.pop_text(a, b, W // 2, y0 + (22 if box else 0) + k * lh, ln, px, color, maxw=900)


def scene_flash(e: Ev, starts, g):
    """Chớp trắng ngắn trên khung ảnh khi chuyển cảnh."""
    for st in starts[1:]:
        e.shape(st, st + FPS_FLASH, g["x"], g["y"], rect(g["w"], g["h"]), WHITE, layer=4,
                extra="\\alpha&H40&\\t(0,120,\\alpha&HFF&)")


def segments(scenes, starts, total, key):
    """Gom các cảnh liên tiếp có cùng giá trị key → [(giá trị, bắt đầu, kết thúc, cảnh đầu)]."""
    segs = []
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        v = sc.get(key)
        end = starts[i + 1] if i + 1 < len(starts) else total
        if segs and segs[-1][0] == v:
            segs[-1][2] = end
        else:
            segs.append([v, st, end, sc])
    return segs


# ------------------------------------------------------------------ 📰 TIN TỨC
def news(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    stories = scr.get("stories") or [{}]
    my, mb = g["y"], g["y"] + g["h"]
    yb, ybox = my - 310, my - 240
    segs = segments(scenes, starts, total, "story")
    n_st = max(1, len(stories))
    for idx, (sv, a, b, _) in enumerate(segs):
        try:
            si = max(1, min(n_st, int(sv or 1)))
        except (TypeError, ValueError):
            si = 1
        story = stories[si - 1] if si - 1 < len(stories) else {}
        slide = "\\move(-1080,{y},0,{y},0,280)"
        e.shape(a, b, 0, yb, rect(1080, 70), RED, layer=1, extra=slide.format(y=yb))
        e.add(a, b, f"\\an4\\fs{44 * K:.0f}\\c{WHITE}\\move(-1000,{yb + 35},60,{yb + 35},0,280){fit(scr.get('band', 'NEWS'), 44, 700)}",
              esc("NEWS ・ " + str(scr.get("band", ""))), 2)
        if scr.get("breaking") and idx == 0:
            blink = "\\t(300,450,\\alpha&HFF&)\\t(450,600,\\alpha&H00&)\\t(600,750,\\alpha&HFF&)\\t(750,900,\\alpha&H00&)"
            e.shape(a + 0.3, total, 850, yb + 12, rrect(180, 48, 8), WHITE, layer=2, extra=blink)
            e.add(a + 0.3, total, f"\\an5\\pos(940,{yb + 36})\\fs{38 * K:.0f}\\c{RED}{blink}",
                  LG.label(p.get("lang"), "breaking"), 3)
        # ô tiêu đề trắng mở xuống, chữ trồi lên
        e.shape(a, b, 0, ybox, rect(1080, 220), LIGHT_PANEL if g.get("light") else WHITE, layer=1,
                extra="\\fscy0\\t(0,250,\\fscy100)" if idx == 0 else "")
        e.add(a + 0.2, b, f"\\an8\\fs{74 * K:.0f}\\c{NAVY}{fit(story.get('headline', ''), 74)}\\fad(150,0)"
                          f"\\move(540,{ybox + 40},540,{ybox + 16},0,220)", esc(story.get("headline", p.get("title", ""))), 2)
        if story.get("subhead"):
            e.text(a + 0.35, b, 540, ybox + 118, story["subhead"], 60, "&H55413A&", layer=2, extra="\\fad(150,0)")
        if story.get("source"):
            e.add(a + 0.6, b, f"\\an3\\pos(1060,{mb - 12})\\fs{28 * K:.0f}\\c{WHITE}\\bord8\\3c{BLACK}\\3a&H60&\\fad(200,0)",
                  esc(LG.label(p.get("lang"), "source") + story["source"]), 3)
    captions(e, scenes, starts, mb + 40, BLACK, box=LIGHT_PANEL if g.get("light") else WHITE)


# ------------------------------------------------------------------ 🏆 TOP
def rank_word(n, lang):
    return LG.label(lang, "rank", n=n)


def rank_badge(n, lang):
    return LG.label(lang, "rank_short", n=n)


def ranking(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    lang = p.get("lang") or "ja"
    my, mb = g["y"], g["y"] + g["h"]
    ink = "&H111111&" if g.get("light") else WHITE
    e.text(0, total, 540, my - 290, scr.get("title1", ""), 70, ink, layer=2, extra="\\fad(250,0)")
    e.add(0, total, f"\\an8\\fs{96 * K:.0f}\\c{YELLOW}\\bord4\\3c{BLACK}{fit(scr.get('title2', ''), 96)}"
                    f"\\fscx40\\fscy40\\t(100,280,\\fscx108\\fscy108)\\t(280,380,\\fscx100\\fscy100)"
                    f"\\pos(540,{my - 205})", esc(scr.get("title2", p.get("title", ""))), 2)
    # gom theo (hạng, dải tên): 2 mục đồng hạng sẽ có dải tên riêng (và màn "第N位" hiện cho từng mục)
    keyed = [dict(sc, _rk=(sc.get("rank"), sc.get("rank_label") or "")) for sc in scenes]
    for (rv, _lbl), a, b, sc in segments(keyed, starts, total, "_rk"):
        try:
            n = int(rv)
        except (TypeError, ValueError):
            continue
        medal = {1: YELLOW, 2: SILVER, 3: BRONZE}.get(n, STEEL)
        if n == 1:   # hạng 1: chớp vàng toàn màn hình
            e.shape(a, a + 0.6, 0, 0, rect(W, H), YELLOW, layer=7, extra="\\alpha&H50&\\t(0,600,\\alpha&HFF&)")
        # màn "第N位" to giữa khung rồi biến mất
        e.shape(a, a + 0.75, g["x"], g["y"], rect(g["w"], g["h"]), BLACK, layer=4,
                extra="\\alpha&H20&\\t(550,750,\\alpha&HFF&)")
        e.add(a, a + 0.75, f"\\an5\\pos(540,{my + g['h'] // 2})\\fs{180 * K:.0f}\\c{medal}\\bord6\\3c{BLACK}"
                           f"\\fscx40\\fscy40\\t(0,180,\\fscx115\\fscy115)\\t(180,300,\\fscx100\\fscy100)"
                           f"\\t(550,750,\\alpha&HFF&)", rank_word(n, lang), 8)
        # huy hiệu ở góc khung
        e.shape(a + 0.6, b, 30, my + 20, rrect(270, 160, 24), medal, layer=5,
                extra="\\fscx0\\fscy0\\t(0,180,\\fscx110\\fscy110)\\t(180,260,\\fscx100\\fscy100)")
        e.text(a + 0.65, b, 165, my + 100, rank_badge(n, lang), 120, "&H111111&", an=5, layer=6,
               extra="\\fad(100,0)", maxw=240)
        # dải vàng tên + số liệu
        label = sc.get("rank_label", "")
        if label:
            e.shape(a + 0.75, b, 0, mb, rect(1080, 90), YELLOW, layer=4, extra=f"\\move(-1080,{mb},0,{mb},0,250)")
            e.add(a + 0.85, b, f"\\an8\\fs{64 * K:.0f}\\c&H111111&{fit(label, 64)}\\move(-500,{mb + 6},540,{mb + 6},0,250)",
                  esc(label), 5)
    captions(e, scenes, starts, mb + 120, ink)


# ------------------------------------------------------------------ 👤 TIỂU SỬ
def _bio_title(s: str) -> list[tuple[str, int]]:
    """Tiêu đề trên cùng của bố cục tiểu sử: vừa 1 dòng thì để 1 dòng to; dài quá (VD dùng nguyên title video
    「…｜増田陸、堤に…」) thì ngắt 2 dòng ở dấu ｜ / 、 / khoảng trắng gần giữa và thu nhỏ chữ cho không tràn màn hình."""
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if not s or text_width(s, 92) <= 860:
        return [(s, 92)] if s else []
    mid, best = len(s) / 2, None
    for i, ch in enumerate(s):
        if ch in "｜|/／、，,。！？!? ・":
            if best is None or abs(i - mid) < abs(best - mid):
                best = i
    if best is None or not (len(s) * 0.25 <= best <= len(s) * 0.75):
        best = int(mid)
        a, b = s[:best], s[best:]
    else:
        keep = s[best] in "、，,。！？!?"
        a, b = s[:best + 1] if keep else s[:best], s[best + 1:]
    a, b = a.strip(" ｜|/／"), b.strip(" ｜|/／")
    px = max(44, min(76, int(76 * 860 / max(text_width(a, 76), text_width(b, 76), 1))))
    return [(a, px), (b, px)]


def biography(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    my = g["y"] - 20
    mb = g["y"] + g["h"] + 20
    for k, (ln, px) in enumerate(lines := _bio_title(scr.get("title") or p.get("title", ""))):
        e.text(0, total, 540, my - 295 + k * (px + 6) - (len(lines) - 1) * 12, ln, px, BROWN, layer=2,
               extra="\\fad(300,0)")
    e.shape(0, total, 540, my - 160, rect(480, 4), TAN, layer=1, an=8, extra="\\fscx0\\t(0,400,\\fscx100)")
    # chương: hiện từng chữ như đang gõ
    for cv, a, b, _ in segments(scenes, starts, total, "chapter"):
        if not cv:
            continue
        s = str(cv)
        step = 0.05
        for k in range(1, len(s) + 1):
            e.text(a + (k - 1) * step, (a + k * step) if k < len(s) else b, 540, my - 140, s[:k], 52, BROWN2, layer=2)
    # năm: huy hiệu ở góc ảnh, chạy số khi sang mốc mới (đã bỏ dòng thời gian ở cuối video)
    prev_year = None
    for yv, a, b, _ in segments(scenes, starts, total, "year"):
        if not yv:
            continue
        yv = str(yv)
        e.shape(a, b, 70, my - 70, rrect(260, 110, 18), BROWN, layer=6)
        if prev_year and re.fullmatch(r"\d{4}", prev_year) and re.fullmatch(r"\d{4}", yv) and prev_year != yv:
            y0, y1 = int(prev_year), int(yv)
            steps = 8
            for k in range(steps):
                val = round(y0 + (y1 - y0) * (k + 1) / steps)
                e.text(a + k * 0.06, (a + (k + 1) * 0.06) if k < steps - 1 else b, 200, my - 15, str(val), 82,
                       CREAM, an=5, layer=7, maxw=230)
        else:
            e.text(a, b, 200, my - 15, yv, 82, CREAM, an=5, layer=7, maxw=230, extra="\\fad(120,0)")
        prev_year = yv
    captions(e, scenes, starts, mb + 50, INK)


# ------------------------------------------------------------------ 💡 CHỦ ĐỀ CHUNG
def general(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    my, mb = g["y"], g["y"] + g["h"]
    t1, t2 = scr.get("title1", ""), scr.get("title2", p.get("title", ""))
    w2 = min(1000, text_width(t2, 100) + 80)
    e.shape(0.15, total, 540 - w2 / 2, my - 170, rect(w2, 95), MARKER, layer=1,
            extra="\\fscx0\\t(0,450,\\fscx100)")
    e.text(0, total, 540, my - 290, t1, 80, BLACK, layer=2, extra="\\fad(200,0)")
    e.text(0, total, 540, my - 205, t2, 100, HL_RED, layer=2,
           extra="\\fscx60\\fscy60\\t(0,200,\\fscx105\\fscy105)\\t(200,300,\\fscx100\\fscy100)")
    captions(e, scenes, starts, mb + 40, WHITE, box=DARKBOX)


# ------------------------------------------------------------------ 🇰🇷 KIỂU SHORTS HÀN QUỐC
KR_YELLOW, KR_RED = "&H32F5F5&", "&H2E26E8&"


def korea(e: Ev, p, scenes, starts, total, g):
    """Nền đen · tiêu đề 2 dòng cố định (vàng / đỏ) · ảnh lớn gần vuông ·
    phụ đề trắng viền đen 1 dòng ngắn đè giữa ảnh · hộp số liệu khi nhắc tới thành tích."""
    scr = p.get("screen") or {}
    my, mh = g["y"], g["h"]
    t1, t2 = scr.get("title1", ""), scr.get("title2", p.get("title", ""))
    e.add(0, total, f"\\an5\\pos(540,{my - 178})\\fs{86 * K:.0f}\\c{KR_YELLOW}\\bord3\\3c{BLACK}{fit(t1, 86, 1020)}"
                    f"\\fad(200,0)", esc(t1), 3)
    e.add(0, total, f"\\an5\\pos(540,{my - 70})\\fs{86 * K:.0f}\\c{KR_RED}\\bord3\\3c{BLACK}{fit(t2, 86, 1020)}"
                    f"\\fad(200,0)", esc(t2), 3)
    cy = my + int(mh * 0.6)
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        # hộp số liệu (VD: 타율 2할 8리 / 1홈런)
        if sc.get("stat"):
            s = str(sc["stat"])
            wpx = min(1000, text_width(s, 54) + 80)
            pop = "\\fscx80\\fscy80\\alpha&HFF&\\t(0,150,\\fscx100\\fscy100\\alpha&H00&)"
            e.shape(st + 0.3, end, 540 - wpx / 2, my + 40, rrect(wpx, 100, 24), "&H1A1A1A&", layer=4,
                    extra="\\1a&H30&" + pop)
            e.add(st + 0.3, end, f"\\an5\\pos(540,{my + 90})\\fs{54 * K:.0f}\\c{WHITE}\\i1{fit(s, 54, wpx - 60)}{pop}",
                  esc(s), 5)
        # phụ đề: mỗi dòng của chunk là 1 cụm ngắn hiện riêng
        for chunk, a, b in chunk_timing(sc, st):
            lines = [x.strip() for x in chunk.split("\n") if x.strip()] or [chunk]
            tot = sum(max(1, len(x.replace(" ", ""))) for x in lines)
            t = a
            for k, ln in enumerate(lines):
                d = (b - a) * max(1, len(ln.replace(" ", ""))) / tot
                e.add(t, t + d if k < len(lines) - 1 else b,
                      f"\\an5\\pos(540,{cy})\\fs{56 * K:.0f}\\c{WHITE}\\bord6\\3c{BLACK}\\shad2\\4c{BLACK}"
                      f"{fit(ln, 56, 980)}", esc(ln), 6)
                t += d


# ------------------------------------------------------------------ 📱 TOÀN MÀN HÌNH (kiểu Shorts Nhật)
# Đo từ video mẫu 「井上尚弥 オリンピックを一晩で諦めた」 (720×1280, nhân 1,5 lên 1080×1920):
# cảnh đầu = thẻ tiêu đề 3 dòng rất to (tên vàng cam / trắng / đỏ) trên 1 ảnh đứng yên; sau đó video kín màn hình,
# phụ đề 1–2 dòng chữ trắng viền đen dày ở GIỮA màn hình, từ khóa vàng 〈〉 / đỏ 〔〕, đổi theo từng cụm (~1 giây).
FS_YELLOW, FS_RED, FS_ORANGE = "&H00E1FF&", "&H1E1EFF&", "&H1EB4FF&"
FS_SUB_PX, FS_SUB_Y, FS_TITLE_Y = 88, 1020, (885, 1077, 1268)


def _marked(line: str, base: str) -> str:
    """Dòng có 〈vàng〉 / 〔đỏ〕 (【】 cũng là đỏ) → chữ ASS đổi màu từng đoạn."""
    out, stack, buf = [], [], ""
    color = {"〈": FS_YELLOW, "〔": FS_RED, "【": FS_RED}
    for ch in line:
        if ch in color:
            out.append(esc(buf)); buf = ""
            stack.append(color[ch])
            out.append(f"{{\\c{stack[-1]}}}")
        elif ch in "〉〕】":
            out.append(esc(buf)); buf = ""
            if stack:
                stack.pop()
            out.append(f"{{\\c{stack[-1] if stack else base}}}")
        elif ch in "《》":
            continue
        else:
            buf += ch
    out.append(esc(buf))
    return "".join(out)


def _marked_timing(scene: dict, t0: float):
    """Giống chunk_timing nhưng GIỮ ký hiệu màu (thời lượng vẫn tính theo chữ đã bỏ ký hiệu)."""
    chunks = [c.strip() for c in scene.get("chunks", []) if MK.strip(c).strip()]
    speech = max(0.3, float(scene["duration"]) - 0.18)
    weights = [max(1, len(MK.strip(c).replace("\n", "").replace(" ", ""))) for c in chunks]
    tot = sum(weights) or 1
    acc, out = t0, []
    for i, (c, wgt) in enumerate(zip(chunks, weights)):
        d = speech * wgt / tot
        end = acc + d if i < len(chunks) - 1 else t0 + float(scene["duration"])
        out.append((c, acc, end))
        acc += d
    return out


def fullscreen(e: Ev, p, scenes, starts, total, g, title: bool = True):
    """title=False (bố cục "fullscreen_plain"): ảnh phủ kín + sub giữa, KHÔNG có thẻ tiêu đề 3 dòng ở cảnh đầu."""
    scr = p.get("screen") or {}
    title_font = "Noto Serif CJK JP Black" if (FONTS / "NotoSerifCJKjp-Black.otf").exists() else ""
    # 1) thẻ tiêu đề (cảnh đầu): 3 dòng to – tên (vàng cam) / chuyện gì (trắng) / kết cục sốc (đỏ)
    lines = [str(scr.get(k) or "").strip() for k in ("title1", "title2", "title3")]
    if not any(lines) and scenes:
        lines = [MK.strip(x) for x in "\n".join(scenes[0].get("chunks", [])).split("\n") if x.strip()][:3]
    lines = [x for x in lines if x][:3] if title else []
    t_end = starts[1] if len(starts) > 1 else total
    if lines:
        ys = FS_TITLE_Y if len(lines) == 3 else ((980, 1172) if len(lines) == 2 else (1077,))
        cols = [FS_ORANGE, WHITE, FS_RED] if len(lines) == 3 else ([FS_ORANGE, FS_RED] if len(lines) == 2 else [FS_RED])
        for k, (ln, y, c) in enumerate(zip(lines, ys, cols)):
            px = min(150, 900 / max(1, len(MK.strip(ln))))
            pop = f"\\fscx70\\fscy70\\alpha&HFF&\\t({k * 90},{k * 90 + 160},\\fscx100\\fscy100\\alpha&H00&)"
            fn = f"\\fn{title_font}" if title_font else ""
            e.add(0, t_end, f"\\an5\\pos(540,{y}){fn}\\fs{px * K:.0f}\\c{c}\\bord11\\3c{BLACK}\\shad5\\4c{BLACK}"
                            f"{fit(MK.strip(ln), px, 980)}{pop}", _marked(ln, c), 8)
    # 2) phụ đề: 1 cụm (1–2 dòng) ở giữa màn hình, chữ trắng viền đen dày, từ khóa vàng / đỏ
    px = FS_SUB_PX
    lh = px * 1.22
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        if i == 0 and lines:
            continue          # cảnh đầu đã có thẻ tiêu đề (giọng đọc đọc chính tiêu đề)
        for chunk, a, b in _marked_timing(sc, st):
            rows = [x for x in chunk.split("\n") if MK.strip(x).strip()]
            y0 = FS_SUB_Y - (len(rows) - 1) * lh / 2
            for k, ln in enumerate(rows):
                e.add(a, b, f"\\an5\\pos(540,{y0 + k * lh:.0f})\\fs{px * K:.0f}\\c{WHITE}\\bord9\\3c{BLACK}"
                            f"\\shad3\\4c{BLACK}{fit(MK.strip(ln), px, 1000)}", _marked(ln, WHITE), 6)


# ------------------------------------------------------------------ 🗺️ BẢN ĐỒ HÀNH TRÌNH
def journey(e: Ev, p, scenes, starts, total, g):
    """Bản đồ vẽ sẵn trong từng mảnh (journey.py); ở đây chỉ có phụ đề DƯỚI bản đồ + chớp trắng khi đổi bản đồ ↔ ảnh."""
    from .journey import SUB_Y, is_map
    _drawn_subs(e, scenes, starts, is_map, SUB_Y)


def dohyo(e: Ev, p, scenes, starts, total, g):
    """⚪ Võ đài vẽ sẵn trong từng mảnh (dohyo.py); phụ đề dưới võ đài + chớp trắng khi đổi võ đài ↔ ảnh/video thật."""
    from .dohyo import SUB_Y, has_bout
    _drawn_subs(e, scenes, starts, has_bout, SUB_Y)


def tactics(e: Ev, p, scenes, starts, total, g):
    """🏟️ Sa bàn vẽ sẵn trong từng mảnh (tactics.py); phụ đề dưới sa bàn + chớp trắng khi đổi sa bàn ↔ ảnh."""
    from .tactics import SUB_Y, has_board
    _drawn_subs(e, scenes, starts, has_board, SUB_Y)


def analysis(e: Ev, p, scenes, starts, total, g):
    """🔍 Dừng hình phân tích: dừng hình, vẽ, siêu chậm, bảng tóm tắt vẽ sẵn trong từng mảnh (analysis.py); ở đây chỉ phụ đề."""
    from .analysis import SUB_Y
    _drawn_subs(e, scenes, starts, lambda s: False, SUB_Y)


def _drawn_subs(e: Ev, scenes, starts, special, sub_y):
    SUB_Y = sub_y
    for i in range(1, len(scenes)):
        if special(scenes[i]) != special(scenes[i - 1]):
            e.shape(starts[i], starts[i] + FPS_FLASH, 0, 0, rect(W, H), WHITE, layer=4,
                    extra="\\alpha&H30&\\t(0,120,\\alpha&HFF&)")
    px = FS_SUB_PX * 0.82
    lh = px * 1.22
    for sc, st in zip(scenes, starts):
        for chunk, a, b in _marked_timing(sc, st):
            rows = [x for x in chunk.split("\n") if MK.strip(x).strip()]
            y0 = SUB_Y - (len(rows) - 1) * lh / 2
            for k, ln in enumerate(rows):
                e.add(a, b, f"\\an5\\pos(540,{y0 + k * lh:.0f})\\fs{px * K:.0f}\\c{WHITE}\\bord8\\3c{BLACK}"
                            f"\\shad3\\4c{BLACK}{fit(MK.strip(ln), px, 1000)}", _marked(ln, WHITE), 6)


# ------------------------------------------------------------------ ⚡ KỊCH TÍNH TRÊN SÂN (drama)
# Đo từ video mẫu 「資格なき審判を懲らしめたMLB捕手の復讐劇」: phụ đề CHỈ ở phía trên khung, neo từ y=350, mỗi dòng cách 89px,
# ~10 chữ / dòng, chữ đen viền trắng; chữ chưa đọc tới màu xám, đọc tới đâu đậm tới đó (karaoke).
DR_MEDIA_Y, DR_MEDIA_H = 605, 810
DR_SUB_TOP, DR_PITCH, DR_PX = 350, 89, 76
DR_INK, DR_GREY, DR_YELLOW, DR_RED = "&H101010&", "&H8A9194&", "&H00D7FF&", "&H2A1EE6&"


def _wrap10(line: str, n: int = 10) -> list[str]:
    line = line.strip()
    if len(line) <= n:
        return [line] if line else []
    return [line[i:i + n] for i in range(0, len(line), n)]


DR_GAP = 32      # khoảng trống tối thiểu giữa dòng chữ cuối và mép trên khung video


def _drama_lines(chunk: str) -> tuple[list[str], float, float]:
    """Ngắt dòng phụ đề kiểu kịch tính: gộp các dòng ngắn (≤10 chữ / dòng) để ít dòng nhất;
    quá 3 dòng thì chia đều thành 3 dòng và thu nhỏ chữ cho vừa (không cắt mất chữ). → (dòng, cỡ chữ, khoảng dòng)"""
    parts = [x.strip() for x in chunk.split("\n") if x.strip()] or [chunk.strip()]
    if all(ord(ch) < 0x2E80 for ch in chunk):       # chữ Latin (Anh / Pháp / Đức): ngắt theo TỪ, không cắt giữa từ
        words = " ".join(parts).split()
        for px in (DR_PX, DR_PX * 0.85, DR_PX * 0.72, DR_PX * 0.6):
            lines: list[str] = []
            for w in words:
                if lines and text_width(MK.strip(lines[-1] + " " + w), px) <= 1000:
                    lines[-1] += " " + w
                else:
                    lines.append(w)
            if len(lines) <= 3:
                break
        return lines, px, DR_PITCH * px / DR_PX
    lines: list[str] = []
    for ln in parts:
        if lines and len(lines[-1]) + len(ln) <= 10:
            lines[-1] += ln
        else:
            lines += _wrap10(ln)
    if len(lines) <= 3:
        return lines, DR_PX, DR_PITCH
    text = "".join(lines)
    n = -(-len(text) // 3)
    px = min(DR_PX, 1000 / n)
    return [text[i:i + n] for i in range(0, len(text), n)], px, DR_PITCH * px / DR_PX


def _mark_key(sc: dict) -> str:
    it = (sc.get("items") or [{}])[0]
    return f"{it.get('file', '')}@{it.get('start', 0)}@{(it.get('crop') or {})}"


def _draw_mark(e: Ev, sc: dict, st: float, end: float, g):
    m = sc.get("mark_pos") or {}
    if not m.get("found") or m.get("key") != _mark_key(sc) or (sc.get("mark") or "none") == "none":
        return
    x = g["x"] + float(m["x"]) * g["w"]
    y = g["y"] + float(m["y"]) * g["h"]
    r = max(45.0, min(260.0, float(m.get("r") or 0.08) * g["w"]))
    a, b = st + float(m.get("t0", 0.4)), min(end, st + float(m.get("t1", 2.8)))
    pop = "\\fscx40\\fscy40\\t(0,170,\\fscx110\\fscy110)\\t(170,250,\\fscx100\\fscy100)\\fad(0,150)"
    kind = sc.get("mark")
    if kind == "circle":       # vòng tròn vàng (như vòng khoanh quả bóng trong video mẫu)
        e.add(a, b, f"\\an5\\pos({x:.0f},{y:.0f})\\p1\\1a&HFF&\\3c{DR_YELLOW}\\bord9\\shad0{pop}", circle(2 * r), 7)
    elif kind == "arrow":      # mũi tên đỏ chỉ vào người, đi từ phía trên bên phải xuống
        path = "m 0 170 l 0 92 l 78 170 m 28 124 l 46 142 l 170 18 l 152 0"
        e.add(a, b, f"\\an7\\pos({x + 6:.0f},{y - 176:.0f})\\p1\\1c{DR_RED}\\3c&HFFFFFF&\\bord4\\shad0{pop}", path, 7)
    elif kind == "question":   # dấu ? đỏ to (như video mẫu khi nói tới phán quyết khó hiểu)
        e.add(a, b, f"\\an1\\pos({x + r * 0.5:.0f},{y - r * 0.4:.0f})\\fs{150 * K:.0f}\\b1\\c{DR_RED}\\3c&HFFFFFF&"
                    f"\\bord7\\shad0{pop}", "?", 7)


def drama(e: Ev, p, scenes, starts, total, g):
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        for chunk, a, b in chunk_timing(sc, st):
            lines, px, pitch = _drama_lines(chunk)
            n_chars = sum(len(x) for x in lines) or 1
            read = max(0.3, (b - a) * 0.9)          # đọc hết câu trước khi đổi cụm sau một chút
            per = read / n_chars
            done = 0
            # khối chữ luôn nằm TRÊN khung video: 1–2 dòng giữ vị trí như video mẫu, 3 dòng thì cả khối dời lên
            top = min(DR_SUB_TOP, DR_MEDIA_Y - DR_GAP - len(lines) * pitch)
            for k, ln in enumerate(lines):
                kara = "".join(f"{{\\k{max(1, round(per * 100))}}}{esc(ch)}" for ch in ln)
                lead = f"{{\\k{round(done * per * 100)}}}" if done else ""
                e.add(a, b, f"\\an8\\pos(540,{top + k * pitch:.0f})\\fs{px * K:.0f}\\b1\\1c{DR_INK}"
                            f"\\2c{DR_GREY}\\3c&HFFFFFF&\\bord6\\shad0{fit(ln, px, 1000)}", "", 6)
                e.rows[-1] = e.rows[-1] + lead + kara      # thẻ karaoke: chữ xám → đậm dần theo giọng đọc
                done += len(ln)
        _draw_mark(e, sc, st, end, g)


BUILDERS = {"news": news, "ranking": ranking, "biography": biography, "general": general, "korea": korea,
            "fullscreen": fullscreen, "drama": drama,
            "fullscreen_plain": lambda *a: fullscreen(*a, title=False), "journey": journey, "tactics": tactics, "analysis": analysis,
            "dohyo": dohyo}


def cover_overlay(e: Ev, scenes, starts, total, g, lang: str = "ja", name: str = "") -> None:
    """🎯 Chữ to của ảnh mở đầu (VD 年俸40億円): vàng viền đen, trên khung ảnh, hiện ngay từ 0,0 s tới hết cảnh 1 (tối đa 2,6 s)."""
    if not scenes:
        return
    from .aigen import LABEL, is_ai
    from .cover import AI_LABEL
    for i, s in enumerate(scenes):              # ảnh AI sửa (cảnh 1) / ảnh, video AI tạo (cảnh bất kỳ) → ghi rõ là hình minh họa
        items = s.get("items") or [{}]
        if any(is_ai(x) for x in items):
            lab = LABEL.get(lang or "ja", LABEL["ja"])
        elif i == 0 and str(items[0].get("src") or "") in ("cover-antigravity", "cover-gemini"):
            if not load_settings().get("ai_edit_label"):     # ⚙️ bạn tắt nhãn “※AI加工イメージ” (mặc định tắt)
                continue
            lab = AI_LABEL.get(lang or "ja", AI_LABEL["ja"])
        else:
            continue
        # đáy khung nằm trong vùng TikTok che (mô tả, ~1440 trở xuống) → đưa nhãn lên góc trên; luôn ở bên trái (bên phải có nút tim)
        low = g["y"] + g["h"] > 1440
        e.text(starts[i], starts[i + 1] if i + 1 < len(starts) else total, g["x"] + (40 if low else 16),
               max(g["y"] + 16, 190) if low else g["y"] + g["h"] - 14, lab, 30, WHITE,
               an=7 if low else 1, layer=9, extra="\\bord3\\3c&H000000&")
    if name == "fullscreen":      # toàn màn hình có tiêu đề 3 dòng to sẵn ở giây đầu → không chồng thêm chữ to (nhãn AI vẫn hiện)
        return
    if not load_settings().get("cover_labels"):
        return
    txt = ((scenes[0].get("cover") or {}).get("text") or "").strip()
    if not txt:
        return
    end = min(starts[1] if len(starts) > 1 else total, 2.6)
    y = g["y"] + max(150 - g["y"], 0) + int(g["h"] * 0.06)     # toàn màn hình: chừa thanh trên của TikTok
    if str(scenes[0].get("era") or "").strip():
        y = g["y"] + 160                                         # có nhãn năm ở góc trên trái → đặt chữ to ngay dưới
    e.text(0, end, W // 2, y, txt, 112, YELLOW, an=8, layer=9, maxw=960,
           extra="\\bord9\\3c&H000000&\\shad5\\4c&H000000&\\4a&H60&")


_ENTER = (re.compile(r"\\fad\(\d+,0\)"), re.compile(r"\\alpha&HFF&"), re.compile(r"\\fscy70(?!\d)"),
          re.compile(r"\\fsc[xy]0(?![\d.])"), re.compile(r"\\fscx40\\fscy40"))


def cover_rows(scenes, starts, total, g, lang: str = "ja") -> list[str]:
    """Bố cục gốc (bóng chày…): chữ to ảnh mở đầu dưới dạng dòng ASS."""
    e = Ev()
    cover_overlay(e, scenes, starts, total, g, lang)
    return e.rows


def first_frame(e: Ev) -> None:
    """🎯 Khung 0,0 s (ảnh TikTok hiện trên feed) phải có sẵn ảnh + chữ: bỏ hiệu ứng hiện dần / bật ra của những dòng bắt đầu
    ngay từ đầu video (chữ hiện đủ ngay, các hiệu ứng khác giữ nguyên)."""
    e.rows = first_frame_rows(e.rows)


def first_frame_rows(rows: list[str]) -> list[str]:
    rows = list(rows)
    for i, r in enumerate(rows):
        parts = r.split(",", 3)
        if len(parts) > 2 and parts[1].startswith("0:00:00.0"):
            head, sep, rest = r.partition("}")
            pre, t_, post = head.partition("\\t(")        # chỉ bỏ trạng thái ban đầu, không đụng hiệu ứng trong \t(...)
            for rx in _ENTER:
                pre = rx.sub("", pre)
            post = _ENTER[0].sub("", post)
            pre = pre.replace("," + parts[1] + ",", ",0:00:00.00,", 1)     # dòng hiện sau 0,05 s → hiện ngay từ 0,0 s
            rows[i] = pre + t_ + post + sep + rest
    return rows


def build_ass(name: str, p: dict, scenes: list, starts: list, total: float, out: Path) -> None:
    g = geometry(name, light=is_light(p))
    e = Ev()
    if name not in ("korea", "fullscreen", "fullscreen_plain", "drama", "journey", "tactics", "analysis", "dohyo"):   # kiểu Hàn / toàn màn hình / kịch tính: cắt cảnh thẳng
        scene_flash(e, starts, g)
    BUILDERS[name](e, p, scenes, starts, total, g)
    cover_overlay(e, scenes, starts, total, g, p.get("lang") or "ja", name)
    first_frame(e)
    font = load_settings().get("subtitle_font") or "Noto Sans CJK JP Black"
    lf, scale = LG.sub_font(p.get("lang"))          # 🔤 video tiếng Anh / Pháp / Đức: Montserrat Black
    if lf:
        font = lf
        e.rows = [re.sub(r"\\fs(\d+)", lambda m: f"\\fs{round(int(m.group(1)) * scale)}", r) for r in e.rows]
        e.rows = [r.replace("\\fnNoto Sans CJK JP Black", "\\fn" + lf) for r in e.rows]
    out.write_text(HEAD.format(W=W, H=H, font=font) + "\n".join(e.rows) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ 🤼 SUMO / ⚽ BÓNG ĐÁ (trên bố cục bóng chày)
STYLE_D = ("Style: D,{font},80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1")
VERMILION, GOLD, PITCH, PITCH2 = "&H1B12B5&", "&H27A2C9&", "&H3D7A0F&", "&HF1F7F1&"


def _plate(e: Ev, a, b, x0, y, w, bar, fill, name, sub, sub_color, name_px=60, sub_px=46):
    """Biển tên góc dưới ảnh, trượt vào từ trái."""
    mv = f"\\move(-{w},{y},0,{y},0,260)"
    e.shape(a, b, 0, y, rect(w, 90), fill, layer=3, extra=mv)
    e.shape(a, b, 0, y, rect(14, 90), bar, layer=4, extra=mv)
    e.add(a + 0.08, b, f"\\an4\\fs{name_px * K:.0f}\\c{WHITE}{fit(name, name_px, w * 0.5)}"
                       f"\\move(-300,{y + 45},{x0},{y + 45},0,260)", esc(name), 5)
    if sub:
        sx = x0 + min(text_width(name, name_px), w * 0.5) + 30
        e.add(a + 0.15, b, f"\\an4\\fs{sub_px * K:.0f}\\c{sub_color}{fit(sub, sub_px, w - sx - 20)}\\fad(150,0)"
                           f"\\pos({sx:.0f},{y + 47})", esc(sub), 5)


def _label_spans(scenes, starts, total, keys):
    """Các khoảng thời gian (gộp cảnh liền nhau) có nói về trận đấu → lúc đó mới hiện nhãn giải đấu."""
    spans = []
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        if any(sc.get(k) for k in keys):
            if spans and abs(spans[-1][1] - st) < 1e-6:
                spans[-1][1] = end
            else:
                spans.append([st, end])
    return spans


def sumo_overlay(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    my, mb = g["y"], g["y"] + g["h"]
    # vạch vàng trên/dưới khung (gợi vòng dây sàn đấu)
    for y in (my - 14, mb + 4):
        e.shape(0, total, 0, y, rect(W, 10), GOLD, layer=1, extra="\\fscx0\\t(0,500,\\fscx100)")
    # nhãn giải đấu góc trên phải ảnh
    if scr.get("basho"):
        wpx = text_width(scr["basho"], 40) + 50
        for a, b in _label_spans(scenes, starts, total, ("banzuke", "name", "kimarite")):
            e.shape(a, b, W - 20 - wpx, my + 24, rrect(wpx, 62, 31), VERMILION, layer=3, extra="\\fad(200,0)")
            e.text(a, b, W - 20 - wpx / 2, my + 30, scr["basho"], 40, WHITE, layer=4, extra="\\fad(200,0)")
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        if sc.get("banzuke"):     # thẻ cấp bậc góc trên trái
            e.shape(st, end, 24, my + 20, rrect(206, 90, 14), "&H111111&", layer=3,
                    extra="\\fscx0\\fscy0\\t(0,160,\\fscx108\\fscy108)\\t(160,240,\\fscx100\\fscy100)")
            e.text(st + 0.05, end, 127, my + 26, sc["banzuke"], 60, "&H5CC3E6&", layer=4, maxw=180,
                   extra="\\fad(120,0)")
        if sc.get("name"):        # biển tên + thành tích
            _plate(e, st, end, 40, mb - 110, 640, VERMILION, "&H000000&", sc["name"], sc.get("record", ""),
                   "&H5CC3E6&")
        if sc.get("kimarite"):    # con dấu đỏ ghi kỹ thuật thắng đóng xuống
            a = st + 0.35
            cx, cy = W - 210, my + g["h"] // 2 + 10
            stamp = "\\frz12\\fscx170\\fscy170\\alpha&HFF&\\t(0,140,\\fscx95\\fscy95\\alpha&H10&)\\t(140,220,\\fscx100\\fscy100)"
            e.add(a, end, f"\\an5\\pos({cx},{cy})\\p1\\1a&HFF&\\3c{VERMILION}\\bord16{stamp}", circle(300), 6)
            word = str(sc["kimarite"])
            lines = [word[: (len(word) + 1) // 2], word[(len(word) + 1) // 2:]] if len(word) > 3 else [word]
            for k, ln in enumerate(lines):
                dy = (k - (len(lines) - 1) / 2) * 100
                e.add(a, end, f"\\an5\\pos({cx},{cy + dy:.0f})\\fs{96 * K:.0f}\\c{VERMILION}{fit(ln, 96, 230)}{stamp}",
                      esc(ln), 7)


def soccer_overlay(e: Ev, p, scenes, starts, total, g):
    scr = p.get("screen") or {}
    my, mb = g["y"], g["y"] + g["h"]
    # nền trắng tinh như bóng chày (đã bỏ nền sọc cỏ)
    if scr.get("league"):
        wpx = text_width(scr["league"], 38) + 50
        for a, b in _label_spans(scenes, starts, total, ("score",)):
            e.shape(a, b, W - 20 - wpx, my + 24, rrect(wpx, 60, 30), PITCH, layer=3, extra="\\fad(200,0)")
            e.text(a, b, W - 20 - wpx / 2, my + 30, scr["league"], 38, WHITE, layer=4, extra="\\fad(200,0)")
    home, away = scr.get("home", ""), scr.get("away", "")
    shown = False
    for i, (sc, st) in enumerate(zip(scenes, starts)):
        end = starts[i + 1] if i + 1 < len(starts) else total
        if sc.get("score") and home and away:   # bảng tỉ số chỉ ở cảnh nói về trận đấu
            pop = "" if shown else "\\fad(150,0)"
            e.shape(st, end, 20, my + 20, rrect(520, 80, 12), "&H111111&", layer=3, extra=pop)
            e.shape(st, end, 20, my + 20, rect(14, 80), "&HE6B458&", layer=4, extra=pop)
            e.text(st, end, 56, my + 33, home[:4], 48, WHITE, an=7, layer=4, extra=pop, maxw=110)
            e.shape(st, end, 172, my + 28, rect(140, 64), WHITE, layer=4, extra=pop)
            e.text(st, end, 242, my + 31, sc["score"], 50, "&H111111&", layer=5, extra=pop, maxw=130)
            e.text(st, end, 330, my + 33, away[:4], 48, WHITE, an=7, layer=4, extra=pop, maxw=110)
            if sc.get("minute"):
                e.text(st, end, 470, my + 38, sc["minute"], 40, "&HB4E69A&", an=7, layer=4, extra=pop, maxw=80)
            shown = True
        if sc.get("player"):
            _plate(e, st, end, 30, mb - 110, 720, "&HFFFFFF&", PITCH, sc["player"], sc.get("team", ""), "&HE5FAD1&")


SPORT_OVERLAYS = {"sumo": sumo_overlay, "soccer": soccer_overlay, "horse": lambda *a: None, "history": lambda *a: None}


def era_rows(scenes, starts, total, g) -> list[str]:
    """Nhãn NĂM to ở góc trên trái ảnh, suốt cảnh đầu (VD: 1985年 / 1997年 ヤクルト) – người xem 35+ thấy năm là dừng lại."""
    if not scenes or not str(scenes[0].get("era") or "").strip() or not load_settings().get("cover_labels"):
        return []
    e = Ev()
    txt = str(scenes[0]["era"]).strip()[:12]
    end = starts[1] if len(starts) > 1 else total
    px = 74
    wpx = min(W - 60, text_width(txt, px) + 64)
    x, y = 28, g["y"] + 26
    pop = "\\fscx0\\fscy0\\t(0,140,\\fscx108\\fscy108)\\t(140,220,\\fscx100\\fscy100)"
    e.shape(0, end, x, y, rrect(wpx, 112, 18), VERMILION, layer=8, extra=pop)
    e.text(0.05, end, x + wpx / 2, y + 12, txt, px, "&HFFFFFF&", layer=9, maxw=wpx - 40, extra="\\fad(120,0)")
    return e.rows


def sport_rows(sport: str, p, scenes, starts, total, g) -> list[str]:
    e = Ev()
    SPORT_OVERLAYS[sport](e, p, scenes, starts, total, g)
    return e.rows
