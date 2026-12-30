"""🔍 Bố cục "Dừng hình phân tích": dừng hình trên VIDEO THẬT, vẽ vòng tròn / mũi tên / đường đo / vùng sáng,
xem siêu chậm, cuối video là bảng tóm tắt 2–3 điểm mấu chốt (không hỏi khán giả).

Mỗi cảnh (AI viết content ghi):
  "play": "A"                 các cảnh cùng một pha bóng → dùng chung một đoạn video
  "freeze": {"moment": "khoảnh khắc cần dừng", "marks": [{"type": "ring"|"arrow"|"line"|"zone",
             "target": "vật / người", "to": "điểm cuối (arrow / line)", "label": "nhãn ngắn"}],
             "badge": {"label": "포구까지", "value": "1.3초", "note": "≈ 눈 깜빡임 0.1초"}, "zoom": true}
  "slow": true                xem lại pha bóng siêu chậm (kèm "badge" nếu có)
  "summary": {"title": "이 도루를 만든 3가지", "points": [{"label": "리드 폭", "value": "3.8m"}]}
Vị trí vẽ do AI xem ảnh (Cài đặt → AI xem ảnh/video, VD Antigravity) tìm trên đúng khung hình sẽ hiện trong video,
lưu ở scene["freeze_pos"] (tọa độ 0–1 của khung dọc 1080×1920). Bạn kéo chỉnh được ở bước Ảnh & video.
"""
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import project as P
from .config import FPS, H, W, ffmpeg_bin
from .tactics import F, text, fit_px

SUB_Y = 1660
BADGE_Y = 1420
LEAD = 1.2            # giây video chạy tới trước lúc dừng hình
SLOW = 0.3            # tốc độ xem siêu chậm
MARK_TYPES = ("ring", "arrow", "line", "zone")
GOLD, WHITE, RED, CYAN, GREEN = (255, 210, 70), (255, 255, 255), (240, 60, 60), (90, 220, 255), (90, 230, 120)
COLORS = {"gold": GOLD, "white": WHITE, "red": RED, "cyan": CYAN, "green": GREEN}
SLOW_TXT = {"ja": "スーパースロー", "ko": "슈퍼 슬로우", "en": "SUPER SLOW", "en_gb": "SUPER SLOW", "de": "SUPERZEITLUPE",
            "fr": "SUPER RALENTI"}


# ------------------------------------------------------------------ dữ liệu
def _s(v, n):
    return str(v or "").strip()[:n]


def clean_freeze(v) -> dict | None:
    if isinstance(v, str):
        try:
            v = json.loads(v) if v.strip() else None
        except ValueError:
            return None
    if not isinstance(v, dict):
        return None
    out = {"moment": _s(v.get("moment"), 120)}
    marks = []
    for m in (v.get("marks") or [])[:4]:
        if not isinstance(m, dict) or m.get("type") not in MARK_TYPES or not _s(m.get("target"), 60):
            continue
        q = {"type": m["type"], "target": _s(m["target"], 60), "label": _s(m.get("label"), 16)}
        if m["type"] in ("arrow", "line"):
            if not _s(m.get("to"), 60):
                continue
            q["to"] = _s(m["to"], 60)
        q["color"] = m.get("color") if m.get("color") in COLORS else ("cyan" if m["type"] == "line" else "gold")
        marks.append(q)
    out["marks"] = marks
    b = v.get("badge")
    if isinstance(b, dict) and _s(b.get("value"), 16):
        out["badge"] = {"label": _s(b.get("label"), 20), "value": _s(b.get("value"), 16), "note": _s(b.get("note"), 26)}
    if v.get("zoom") in (True, "true", 1):
        out["zoom"] = True
    return out if out["moment"] or marks or out.get("badge") else None


def clean_summary(v) -> dict | None:
    if isinstance(v, str):
        try:
            v = json.loads(v) if v.strip() else None
        except ValueError:
            return None
    if not isinstance(v, dict):
        return None
    pts = []
    for q in (v.get("points") or [])[:3]:
        if isinstance(q, dict) and _s(q.get("label"), 18):
            pts.append({"label": _s(q["label"], 18), "value": _s(q.get("value"), 12)})
    if not pts:
        return None
    return {"title": _s(v.get("title"), 22), "points": pts}


def clean_badge(v) -> dict | None:
    if isinstance(v, dict) and _s(v.get("value"), 16):
        return {"label": _s(v.get("label"), 20), "value": _s(v.get("value"), 16), "note": _s(v.get("note"), 26)}
    return None


def scene_kind(s: dict) -> str | None:
    if isinstance(s.get("summary"), dict) and s["summary"].get("points"):
        return "summary"
    it = (s.get("items") or [{}])[0]
    if it.get("kind") != "video":
        return None
    if isinstance(s.get("freeze"), dict):
        return "freeze"
    if s.get("slow"):
        return "slow"
    return None


def key(s: dict) -> str:
    """Dấu vân tay: đổi đoạn video / vùng cắt / nội dung cần vẽ → vị trí cũ không còn đúng."""
    it = (s.get("items") or [{}])[0]
    fz = s.get("freeze") or {}
    raw = json.dumps([it.get("file"), round(float(it.get("start", 0)), 2), it.get("crop"), fz.get("moment"),
                      [(m.get("type"), m.get("target"), m.get("to")) for m in fz.get("marks") or []]], ensure_ascii=False)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


def pos_ok(s: dict) -> bool:
    fp = s.get("freeze_pos") or {}
    return fp.get("key") == key(s) and "t" in fp


# ------------------------------------------------------------------ khung hình
def _vf(src: Path, it: dict, speed: float = 1.0) -> str:
    """Cùng cách cắt / phóng với render.video_part (bố cục phủ kín màn hình dọc)."""
    from .highlight import video_size
    w, h = video_size(src)
    w, h = w or 1920, h or 1080
    pre = ""
    crop = it.get("crop")
    if crop:
        cw, ch = float(crop.get("w", 1)), float(crop.get("h", 1))
        pre = (f"crop=trunc(iw*{cw:.4f}/2)*2:trunc(ih*{ch:.4f}/2)*2:trunc(iw*{float(crop.get('x', 0)):.4f}):"
               f"trunc(ih*{float(crop.get('y', 0)):.4f}),")
        w, h = w * cw, h * ch
    if speed != 1.0:
        pre += f"setpts=PTS/{speed:.4f},"
    if w / max(h, 1) >= (W / H) * 0.8:
        return f"{pre}fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    return f"{pre}fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"


def display_frame(src: Path, it: dict, t: float, out: Path) -> Path | None:
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", str(src), "-frames:v", "1",
                    "-vf", _vf(src, it), "-q:v", "3", str(out)], capture_output=True)
    return out if out.exists() else None


def frames(src: Path, it: dict, t0: float, dur: float, speed: float = 1.0):
    """Đọc lần lượt từng khung (1080×1920, RGB) của đoạn video, không giữ cả đoạn trong bộ nhớ."""
    n_src = dur * speed + 0.4
    proc = subprocess.Popen([ffmpeg_bin(), "-v", "error", "-ss", f"{max(0.0, t0):.3f}", "-t", f"{n_src:.3f}",
                             "-i", str(src), "-vf", _vf(src, it, speed), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = W * H * 3
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield Image.frombytes("RGB", (W, H), buf)
    finally:
        proc.stdout.close()
        proc.wait()


# ------------------------------------------------------------------ AI xem ảnh tìm chỗ vẽ
PROMPT = """画像1〜{n}は、同じスポーツ映像から少しずつ時間をずらして取った {n} コマです（縦長に切り抜いた、実際に動画に出る画面）。
薄い格子線と数字は位置の目安です（横: 左端0.0 → 右端1.0、縦: 上端0.0 → 下端1.0）。
このシーンのナレーション:「{text}」
止めたい瞬間:「{moment}」

1. 「止めたい瞬間」に一番近いコマの番号を frame に（1〜{n}）。
2. そのコマで、次の対象がどこにあるかを答える（座標は 0〜1、小数2桁）:
{marks}
- ring: 対象の中心 x, y と、ちょうど囲む円の半径 r（画面の横幅に対する割合、0.03〜0.25）。人物は上半身〜足元の中心、ボールなど小さい物は物そのもの。
- arrow / line: 始点（target）の x0, y0 と終点（to）の x1, y1。line は2点間の距離を示す線、arrow は動き・送球・走る方向。
- zone: 範囲の中心 x, y と横半径 rx・縦半径 ry（0.05〜0.45）。
- 画面に写っていない・はっきり分からない対象は found を false に（推測で答えない）。
JSONのみ: {{"frame": 3, "why": "1塁走者がリードを取っている", "marks": [{{"i": 1, "found": true, "x": 0.52, "y": 0.41, "r": 0.06}}]}}"""


def _mark_line(i, m):
    if m["type"] in ("arrow", "line"):
        return f"  {i}. {m['type']}: 「{m['target']}」→「{m['to']}」"
    return f"  {i}. {m['type']}: 「{m['target']}」"


def _num(d, k, lo, hi, dv):
    try:
        return max(lo, min(hi, float(d.get(k, dv))))
    except (TypeError, ValueError):
        return dv


def parse_marks(data: dict, marks: list[dict]) -> list[dict]:
    out = []
    got = {int(_num(m, "i", 0, 99, 0)): m for m in (data.get("marks") or []) if isinstance(m, dict)}
    for i, m in enumerate(marks, 1):
        a = got.get(i) or {}
        q = {"type": m["type"], "label": m.get("label", ""), "color": m.get("color", "gold"), "found": bool(a.get("found"))}
        if m["type"] == "ring":
            q.update(x=_num(a, "x", 0, 1, .5), y=_num(a, "y", 0, 1, .5), r=_num(a, "r", .03, .25, .07))
        elif m["type"] == "zone":
            q.update(x=_num(a, "x", 0, 1, .5), y=_num(a, "y", 0, 1, .5), rx=_num(a, "rx", .05, .45, .15),
                     ry=_num(a, "ry", .05, .45, .1))
        else:
            q.update(x0=_num(a, "x0", 0, 1, .4), y0=_num(a, "y0", 0, 1, .5), x1=_num(a, "x1", 0, 1, .6),
                     y1=_num(a, "y1", 0, 1, .5))
        out.append(q)
    return out


def _times(src: Path, it: dict, n: int = 6) -> list[float]:
    from .highlight import probe_duration
    total = probe_duration(src) or 0
    a = float(it.get("start", 0))
    b = a + 7.0
    if total:
        b = min(b, total - 0.2)
    if b - a < 1:
        a = max(0.0, b - 1)
    return [round(a + (b - a) * (i + 0.5) / n, 2) for i in range(n)]


def locate(pid: str, log, force: bool = False, only: list[str] | None = None) -> int:
    """Nhờ AI xem ảnh chọn khung hình dừng + chỗ vẽ cho các cảnh "freeze". Trả về số cảnh tìm được."""
    from . import layouts as LAY
    from . import vision as VIS
    from .marks import _with_grid
    p = P.load(pid)
    if LAY.resolve(p) != "analysis":
        return 0
    todo = [s for s in p["scenes"] if scene_kind(s) == "freeze" and (not only or s["id"] in only)
            and (force or not pos_ok(s))]
    if not todo:
        return 0
    base = P.pdir(pid)
    d = base / "media" / "_freeze"
    d.mkdir(parents=True, exist_ok=True)
    use_ai = VIS.provider() != "off"
    log(f"🔍 Nhờ {VIS.provider_name()} xem khung hình, chọn lúc dừng và chỗ vẽ ở {len(todo)} cảnh..." if use_ai
        else "🔍 Đang tắt AI xem ảnh (Cài đặt) → dừng hình ở giữa đoạn, không tự đặt chỗ vẽ (bạn tự đặt ở bước Ảnh & video)")
    found = 0
    for s in todo:
        it = s["items"][0]
        src = base / it["file"]
        fz = s["freeze"]
        times = _times(src, it)
        pos = {"key": key(s), "t": times[len(times) // 2], "marks": parse_marks({}, fz.get("marks") or []), "why": ""}
        if use_ai and src.exists():
            imgs = []
            for k, t in enumerate(times, 1):
                f = display_frame(src, it, t, d / f"{s['id']}_{k}.jpg")
                if f:
                    imgs.append((t, _with_grid(f, d / f"{s['id']}_{k}_g.jpg")))
            if imgs:
                ml = "\n".join(_mark_line(i, m) for i, m in enumerate(fz.get("marks") or [], 1)) or "  （対象なし: frame だけ答える）"
                try:
                    data = VIS.ask_json(PROMPT.format(n=len(imgs), text=P.scene_plain_text(s), moment=fz.get("moment") or "",
                                                      marks=ml), [g for _, g in imgs], d, timeout=300)
                    k = int(_num(data, "frame", 1, len(imgs), (len(imgs) + 1) // 2))
                    pos.update(t=imgs[k - 1][0], marks=parse_marks(data, fz.get("marks") or []),
                               why=_s(data.get("why"), 80), ai=True)
                    n_ok = sum(1 for m in pos["marks"] if m["found"])
                    found += 1
                    log(f"  {s['id']}: dừng ở {pos['t']:.1f}s (khung {k}/{len(imgs)}) – {pos['why']} · "
                        f"tìm được {n_ok}/{len(pos['marks'])} chỗ vẽ")
                except Exception as e:  # noqa: BLE001
                    log(f"  {s['id']}: AI xem ảnh lỗi ({str(e)[:100]}) → dừng ở giữa đoạn, chưa có chỗ vẽ"
                        " (bạn tự đặt ở bước Ảnh & video)")
        P.update(pid, lambda pp, sid=s["id"], pos=pos: next(x for x in pp["scenes"] if x["id"] == sid)
                 .__setitem__("freeze_pos", pos))
    return found


def job(pid: str, log) -> None:
    """Nút 🔍 Nhờ AI đặt lại chỗ vẽ."""
    n = locate(pid, log, force=True)
    log(f"🔍 Xong: {n} cảnh có vị trí dừng hình + chỗ vẽ.", 1.0)


# ------------------------------------------------------------------ vẽ
def _ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _pop(t):
    t = max(0.0, min(1.0, t))
    return (1 - (1 - t) ** 3) * (1 + 0.12 * math.sin(t * math.pi))


def label(d, xy, s, col, k, size=42):
    if k <= 0.02 or not s:
        return
    sz = max(10, int(fit_px(s, size, 900) * k))
    tw = F(sz).getlength(s) + 40
    x = max(tw / 2 + 10, min(W - tw / 2 - 10, xy[0]))
    y = max(sz + 10, min(H - sz - 10, xy[1]))
    d.rounded_rectangle([x - tw / 2, y - sz * 0.8, x + tw / 2, y + sz * 0.8], radius=14, fill=(0, 0, 0, 215), outline=col, width=4)
    text(d, (x, y), s, sz, fill=col)


def _count(value: str, k: float) -> str:
    m = re.search(r"\d+(?:[.,]\d+)?", value)
    if not m or k >= 1:
        return value
    num = m.group(0)
    dec = len(num.split(".")[-1]) if "." in num else len(num.split(",")[-1]) if "," in num else 0
    v = float(num.replace(",", ".")) * k
    s = f"{v:.{dec}f}"
    if "," in num:
        s = s.replace(".", ",")
    return value[:m.start()] + s + value[m.end():]


def badge(img, b: dict, k: float, y=BADGE_Y):
    if not b or k <= 0.01:
        return
    d = ImageDraw.Draw(img)
    a = _pop(k * 2.5)
    val = _count(b["value"], _ease(k * 1.4))
    lab, note = b.get("label") or "", b.get("note") or ""
    vw = F(84).getlength(val)
    lw = F(38).getlength(lab)
    w = max(vw, lw, F(36).getlength(note)) + 90
    h = 200 + (54 if note else 0)
    x0 = W / 2 - w * a / 2
    d.rounded_rectangle([x0, y - h / 2, x0 + w * a, y + h / 2], radius=26, fill=(0, 0, 0, int(215 * min(1, a))),
                        outline=GOLD, width=5)
    if a > 0.6:
        text(d, (W / 2, y - h / 2 + 46), lab, 38, fill=(230, 230, 230))
        text(d, (W / 2, y - h / 2 + 120), val, 84, fill=GOLD, stroke=3)
        if note:
            text(d, (W / 2, y + h / 2 - 44), note, 36, fill=WHITE)


def _px(m):
    if m["type"] in ("ring", "zone"):
        return [(m["x"] * W, m["y"] * H)]
    return [(m["x0"] * W, m["y0"] * H), (m["x1"] * W, m["y1"] * H)]


def spot_mask(marks: list[dict]) -> Image.Image:
    mask = Image.new("L", (W, H), 255)
    md = ImageDraw.Draw(mask)
    for m in marks:
        if m["type"] == "ring":
            r = max(150, m["r"] * W * 2.2)
            x, y = m["x"] * W, m["y"] * H
            md.ellipse([x - r, y - r * 1.2, x + r, y + r * 1.2], fill=0)
        elif m["type"] == "zone":
            x, y, rx, ry = m["x"] * W, m["y"] * H, m["rx"] * W * 1.15, m["ry"] * H * 1.15
            md.ellipse([x - rx, y - ry, x + rx, y + ry], fill=0)
        else:
            for x, y in _px(m):
                md.ellipse([x - 150, y - 170, x + 150, y + 170], fill=0)
    return mask.filter(ImageFilter.GaussianBlur(45))


def draw_mark(img, m, k, t):
    if k <= 0.01:
        return
    col = COLORS.get(m.get("color"), GOLD)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lab_at = None
    if m["type"] == "ring":
        x, y = m["x"] * W, m["y"] * H
        r = m["r"] * W * _pop(k / 0.5) * (1 + 0.04 * math.sin(t * 6))
        d.ellipse([x - r, y - r, x + r, y + r], outline=col + (255,), width=9)
        lab_at = (x, y - r - 50)
    elif m["type"] == "zone":
        x, y, rx, ry = m["x"] * W, m["y"] * H, m["rx"] * W, m["ry"] * H
        a = _ease(k / 0.5)
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=col + (int(80 * a),), outline=col + (int(255 * a),), width=6)
        lab_at = (x, y)
    else:
        (x0, y0), (x1, y1) = _px(m)
        u = _ease(k / 0.7)
        xe, ye = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        if m["type"] == "line":
            d.line([(x0, y0), (xe, ye)], fill=col + (255,), width=10)
            for (px, py) in ((x0, y0), (xe, ye)):
                d.ellipse([px - 12, py - 12, px + 12, py + 12], fill=col + (255,))
        else:
            n = 24
            pts = []
            for i in range(n + 1):
                v = u * i / n
                bow = math.sin(v / max(u, 1e-3) * math.pi) * 0.12 * math.dist((x0, y0), (x1, y1)) if u > 0 else 0
                pts.append((x0 + (x1 - x0) * v, y0 + (y1 - y0) * v - bow))
            if len(pts) >= 2:
                d.line(pts, fill=col + (255,), width=12, joint="curve")
                if u > 0.15:
                    p, q = pts[-2], pts[-1]
                    a = math.atan2(q[1] - p[1], q[0] - p[0])
                    s = 38
                    d.polygon([(q[0] + s * math.cos(a), q[1] + s * math.sin(a)), (q[0] + s * 0.7 * math.cos(a + 2.4), q[1] + s * 0.7 * math.sin(a + 2.4)),
                               (q[0] + s * 0.7 * math.cos(a - 2.4), q[1] + s * 0.7 * math.sin(a - 2.4))], fill=col + (255,))
        lab_at = ((x0 + x1) / 2, (y0 + y1) / 2 - 60)
    sh = lay.filter(ImageFilter.GaussianBlur(4))
    sh.putalpha(sh.getchannel("A").point(lambda v: int(v * 0.6)))
    blk = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    blk.putalpha(sh.getchannel("A"))
    img.alpha_composite(blk)
    img.alpha_composite(lay)
    if m.get("label") and lab_at:
        label(ImageDraw.Draw(img), lab_at, m["label"], col, _pop((k - 0.25) / 0.4))


def _pause(img, k):
    if k <= 0.02:
        return
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([W / 2 - 80, 820, W / 2 + 80, 980], radius=28, fill=(0, 0, 0, int(160 * k)))
    for xx in (-32, 12):
        d.rectangle([W / 2 + xx, 855, W / 2 + xx + 20, 945], fill=(255, 255, 255, int(255 * k)))


def _flash(img, k):
    if k > 0.01:
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * k))))


def _zoom(img, cx, cy, k):
    if k <= 1.001:
        return img
    w, h = W / k, H / k
    x0 = min(max(0, cx - w / 2), W - w)
    y0 = min(max(0, cy - h / 2), H - h)
    return img.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.BICUBIC)


class FreezeArt:
    """Lớp vẽ của 1 cảnh dừng hình theo thời gian h (giây kể từ lúc dừng)."""

    def __init__(self, s: dict, hold: float):
        fp = s.get("freeze_pos") or {}
        self.marks = [m for m in (fp.get("marks") or []) if m.get("found")] if pos_ok(s) else []
        self.badge = (s.get("freeze") or {}).get("badge")
        self.zoom = bool((s.get("freeze") or {}).get("zoom")) and self.marks
        self.hold = hold
        self.mask = spot_mask(self.marks) if self.marks else None
        n = len(self.marks)
        self.t_mark = [0.5 + i * min(0.8, max(0.35, (hold * 0.6 - 0.5) / max(1, n))) for i in range(n)]
        self.t_badge = min(max(1.0, (self.t_mark[-1] + 0.6) if n else 0.6), max(0.3, hold - 1.2))
        if self.marks:
            pts = [p for m in self.marks for p in _px(m)]
            self.center = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def draw(self, base: Image.Image, h: float) -> Image.Image:
        img = base.convert("RGBA")
        if self.mask is not None:
            dk = _ease(h / 0.5)
            dark = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            dark.putalpha(self.mask.point(lambda v: int(v * 0.6 * dk)))
            img.alpha_composite(dark)
        for m, t0 in zip(self.marks, self.t_mark):
            draw_mark(img, m, h - t0, h)
        if self.zoom:
            k = 1 + 0.28 * _ease((h - self.hold * 0.55) / 0.8)
            img = _zoom(img, *self.center, k)
        _pause(img, _ease(h / 0.2) * (1 - _ease((h - 1.1) / 0.3)))
        badge(img, self.badge, (h - self.t_badge) / 1.0)
        _flash(img, 1 - h / 0.12)
        return img


def _encoder(out: Path, n: int, venc):
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-frames:v", str(n), "-r", str(FPS),
           *(venc or ["-c:v", "libx264", "-pix_fmt", "yuv420p"]), "-an", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def _finish(proc, what):
    try:
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    proc.stderr.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg lỗi ({what}):\n" + err[-800:])


def freeze_part(base: Path, s: dict, D: float, out: Path, venc=None) -> None:
    it = s["items"][0]
    src = base / it["file"]
    n = max(2, round(D * FPS))
    fp = s.get("freeze_pos") or {}
    tf = float(fp["t"]) if pos_ok(s) else float(it.get("start", 0)) + min(3.0, D / 2)
    lead = min(LEAD, D * 0.3, tf)
    n_play = round(lead * FPS)
    art = FreezeArt(s, D - lead)
    proc = _encoder(out, n, venc)
    last, i = None, 0
    try:
        for fr in frames(src, it, tf - lead, lead + 0.2):
            if i >= n_play:
                last = last or fr
                break
            proc.stdin.write(fr.tobytes())
            last, i = fr, i + 1
        if last is None:
            last = Image.new("RGB", (W, H), (0, 0, 0))
        still = display_frame(src, it, tf, out.with_suffix(".freeze.jpg"))
        if still:
            last = Image.open(still).convert("RGB").resize((W, H))
        while i < n:
            proc.stdin.write(art.draw(last, (i - n_play) / FPS).convert("RGB").tobytes())
            i += 1
    except BrokenPipeError:
        pass
    _finish(proc, "dừng hình")


def slow_part(base: Path, s: dict, D: float, out: Path, venc=None, lang: str = "ja") -> None:
    it = s["items"][0]
    src = base / it["file"]
    n = max(2, round(D * FPS))
    fp = s.get("freeze_pos") or {}
    t0 = float(it.get("start", 0))
    b = clean_badge(s.get("badge")) or (s.get("freeze") or {}).get("badge")
    proc = _encoder(out, n, venc)
    i, last = 0, None
    tag = SLOW_TXT.get(lang, "SUPER SLOW")
    try:
        for fr in frames(src, it, t0, D, SLOW):
            if i >= n:
                break
            last = fr
            proc.stdin.write(_slow_overlay(fr, i / FPS, D, tag, b).tobytes())
            i += 1
        while i < n:
            proc.stdin.write(_slow_overlay(last or Image.new("RGB", (W, H)), i / FPS, D, tag, b).tobytes())
            i += 1
    except BrokenPipeError:
        pass
    _finish(proc, "siêu chậm")


def _slow_overlay(fr, t, D, tag, b):
    img = fr.convert("RGBA")
    d = ImageDraw.Draw(img)
    text(d, (W - 50, 330), tag, 46, fill=GOLD, anchor="rm", stroke=5)
    text(d, (W - 50, 385), f"×{SLOW}", 32, fill=WHITE, anchor="rm", stroke=4)
    if b:
        badge(img, b, (t - D * 0.4) / 1.0)
    _flash(img, 1 - t / 0.12)
    return img.convert("RGB")


def summary_part(bg: Image.Image | None, s: dict, D: float, out: Path, venc=None) -> None:
    sm = s["summary"]
    n = max(2, round(D * FPS))
    if bg is None:
        bg = Image.new("RGB", (W, H), (12, 14, 28))
    bg = bg.convert("RGBA").resize((W, H))
    bg = bg.filter(ImageFilter.GaussianBlur(6))
    pts = sm["points"]
    proc = _encoder(out, n, venc)
    try:
        for i in range(n):
            t = i / FPS
            img = bg.copy()
            img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(140 * _ease(t / 0.4)))))
            d = ImageDraw.Draw(img)
            a = _pop((t - 0.2) / 0.5)
            top, rowh = 760, 150
            h = 170 + rowh * len(pts)
            if a > 0.02:
                w = 880 * a
                d.rounded_rectangle([W / 2 - w / 2, top, W / 2 + w / 2, top + h], radius=34, fill=(10, 14, 30, 235),
                                    outline=GOLD, width=5)
                if a > 0.7 and sm.get("title"):
                    text(d, (W / 2, top + 80), sm["title"], fit_px(sm["title"], 56, 800), fill=GOLD)
            step = min(0.7, max(0.35, (D - 1.5) / max(1, len(pts)) * 0.5))
            for k, q in enumerate(pts):
                b = _pop((t - 0.8 - step * k) / 0.4)
                if b <= 0.02:
                    continue
                y = top + 200 + k * rowh
                col = (GOLD, WHITE, GREEN)[k % 3]
                d.ellipse([170, y - 42, 254, y + 42], fill=col)
                text(d, (212, y), str(k + 1), int(50 * b), fill=(20, 20, 30))
                text(d, (290, y), q["label"], int(fit_px(q["label"], 50, 420) * b), anchor="lm")
                if q.get("value"):
                    text(d, (920, y), q["value"], int(fit_px(q["value"], 60, 300) * b), anchor="rm", fill=col, stroke=3)
            if t > 0.8 + step * len(pts) + 0.4:
                y = top + 200
                d.rounded_rectangle([140, y - 64, 940, y + 64], radius=20, outline=GOLD, width=6)
            proc.stdin.write(img.convert("RGB").tobytes())
    except BrokenPipeError:
        pass
    _finish(proc, "bảng tóm tắt")


def summary_bg(base: Path, s: dict, rdir: Path) -> Image.Image | None:
    it = (s.get("items") or [{}])[0]
    try:
        if it.get("kind") == "video":
            f = display_frame(base / it["file"], it, float(it.get("start", 0)) + 0.5, rdir / f"sum_{s['id']}.jpg")
            return Image.open(f) if f else None
        if it.get("kind") == "image" and it.get("file"):
            from .layouts import geometry
            from .render import prepare_image
            f = prepare_image(base / it["file"], rdir / f"sum_{s['id']}.jpg", geometry("analysis"), it.get("focus"))
            return Image.open(f)
    except Exception:  # noqa: BLE001
        return None
    return None


def editor_frame(pid: str, sid: str) -> Path | None:
    """Ảnh khung dừng (cho ô kéo chỉnh chỗ vẽ trên giao diện)."""
    p = P.load(pid)
    s = next((x for x in p["scenes"] if x["id"] == sid), None)
    if not s or scene_kind(s) != "freeze":
        return None
    it = s["items"][0]
    base = P.pdir(pid)
    fp = s.get("freeze_pos") or {}
    t = float(fp["t"]) if pos_ok(s) else float(it.get("start", 0)) + 1.5
    d = base / "media" / "_freeze"
    d.mkdir(parents=True, exist_ok=True)
    return display_frame(base / it["file"], it, t, d / f"{sid}_edit.jpg")
