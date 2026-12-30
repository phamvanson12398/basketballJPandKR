"""Ghép video cuối cùng bằng FFmpeg.

Bố cục "sports" (giống video mẫu): nền trắng, khung ảnh/video ở giữa, sub chữ đen đậm
TRÊN/DƯỚI khung. Các thể loại khác dùng bố cục chuyển động trong layouts.py.
Mọi phần dựng (ảnh, video, khung trống) nhận "g" = vị trí/màu nền của bố cục.
"""
import time
import functools
import random
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from . import project as P
from . import languages as LG
from .config import (FONTS, FPS, H, ROOT, SUB_LINE_SPACING, W, ffmpeg_bin, ffprobe_bin,
                     layout, load_settings, BGM)
from . import layouts as LAY
from . import markup as MK
from .config import SWITCH_SEC, switch_sec
from .media import n_images_for

ZOOM_SCALE = 3  # ảnh chuẩn bị ở 3x để zoom mượt, không giật


def run(cmd: list[str], cwd: Path | None = None) -> None:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("FFmpeg lỗi:\n" + (r.stderr or "")[-1500:])


@functools.lru_cache(maxsize=1)
def encoder() -> str:
    pref = load_settings().get("video_encoder", "auto")
    if pref in ("libx264", "h264_nvenc"):
        return pref
    r = subprocess.run([ffmpeg_bin(), "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.2",
                        "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True)
    return "h264_nvenc" if r.returncode == 0 else "libx264"


def venc(final: bool) -> list[str]:
    if encoder() == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19" if final else "17",
                "-b:v", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "medium" if final else "veryfast", "-crf", "19" if final else "16",
            "-pix_fmt", "yuv420p"]


# ------------------------------------------------------------------ ảnh
def focus_offset(w: int, h: int, cw: int, ch: int, focus, faces=()) -> tuple[int, int] | None:
    """Vị trí cắt theo vùng AI khoanh (focus = [x0, y0, x1, y1], tỉ lệ 0–1 của ảnh):
    vùng nằm giữa khung; vùng cao hơn khung → giữ phần trên (đầu người); có mặt người thì không để mặt ra ngoài khung."""
    try:
        x0, y0, x1, y1 = (float(v) for v in focus)
    except Exception:  # noqa: BLE001
        return None
    if not (0 <= x0 < x1 <= 1.001 and 0 <= y0 < y1 <= 1.001):
        return None
    bx0, by0, bx1, by1 = x0 * w, y0 * h, x1 * w, y1 * h
    x = (bx0 + bx1) / 2 - cw / 2
    y = by0 - ch * 0.06 if by1 - by0 > ch else (by0 + by1) / 2 - ch / 2
    for f in faces[:1]:          # mặt chính phải nằm trọn trong khung
        fx0, fy0, fx1, fy1 = f[0], f[1], f[0] + f[2], f[1] + f[3]
        if fx1 - fx0 < cw and fy1 - fy0 < ch:
            x = min(max(x, fx1 - cw + 4), fx0 - 4)
            y = min(max(y, fy1 - ch + 4), fy0 - 4)
    x = min(max(0, round(x)), max(0, w - cw))
    y = min(max(0, round(y)), max(0, h - ch))
    return x, y


def smart_offset(im: Image.Image, cw: int, ch: int, focus=None) -> tuple[int, int]:
    """Chọn vị trí cắt (cw x ch trên ảnh im) giữ được người: ưu tiên vùng có màu da + nhiều chi tiết,
    hơi nghiêng lên nửa trên (mặt thường ở trên). Không cần model nhận diện khuôn mặt."""
    if cw >= im.width and ch >= im.height:
        return 0, 0
    from .face import face_crop, main_faces
    faces = main_faces(im)
    pos = focus_offset(im.width, im.height, cw, ch, focus, faces) if focus else None   # 🤖 AI khoanh chỗ cần giữ
    if pos:
        return pos
    pos = face_crop(im.width, im.height, cw, ch, faces)   # có mặt người → giữ trọn mặt, mặt ở 1/3 trên
    if pos:
        return pos
    sw = 160
    sc = sw / im.width
    small = im.resize((sw, max(1, round(im.height * sc))))
    a = np.asarray(small.convert("YCbCr"), dtype=np.float32)
    cb, cr = a[..., 1], a[..., 2]
    skin = ((cr > 135) & (cr < 180) & (cb > 85) & (cb < 135)).astype(np.float32)
    gray = a[..., 0]
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    detail = np.clip((gx + gy) / 60, 0, 1)
    hh = small.height
    rows = np.linspace(1.15, 0.75, hh)[:, None]        # nửa trên được ưu tiên hơn
    score = (1.8 * skin + detail) * rows
    integ = np.pad(score, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    w, h = max(1, round(cw * sc)), max(1, round(ch * sc))
    best, bx, by = -1.0, 0, 0
    for y in range(0, max(1, small.height - h + 1), 2):
        for x in range(0, max(1, sw - w + 1), 2):
            v = integ[y + h, x + w] - integ[y, x + w] - integ[y + h, x] + integ[y, x]
            # phạt nhẹ khi lệch xa giữa ảnh, tránh cắt sát mép không cần thiết
            v -= 0.02 * score.sum() * abs((x + w / 2) / sw - 0.5)
            if v > best:
                best, bx, by = v, x, y
    return (min(im.width - cw, max(0, round(bx / sc))), min(im.height - ch, max(0, round(by / sc))))


def _on_white(im: Image.Image) -> Image.Image:
    """Ảnh PNG trong suốt (いらすとや…) → đặt lên nền trắng (convert thẳng sang RGB sẽ ra nền đen)."""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        return bg
    return im.convert("RGB")


def _white_border(im: Image.Image) -> bool:
    """Viền ảnh gần như toàn màu trắng → là hình minh họa / bản đồ trên nền trắng."""
    a = np.asarray(im.convert("L").resize((200, max(2, round(200 * im.height / max(im.width, 1))))))
    b = max(2, a.shape[0] // 20)
    edge = np.concatenate([a[:b].ravel(), a[-b:].ravel(), a[:, :10].ravel(), a[:, -10:].ravel()])
    return float((edge > 238).mean()) > 0.9


def prepare_image(src: Path, dst: Path, g: dict, focus=None) -> Path:
    """Đưa ảnh vào khung (không làm mờ, không viền trắng).
    Mọi tỉ lệ (ngang / vuông / dọc) được phóng cho kín khung rồi cắt vào chỗ có người (smart_offset).
    Muốn giữ vùng khác thì dùng công cụ ✂️ Cắt ảnh."""
    tw, th = g["w"] * ZOOM_SCALE, g["h"] * ZOOM_SCALE
    im = _on_white(Image.open(src))
    if g.get("illust_fit") and _white_border(im):
        # hình minh họa nền trắng (いらすとや, bản đồ…): hiện TRỌN hình, nằm giữa nền trắng như video mẫu
        s = min(tw * 0.86 / im.width, th * 0.8 / im.height)
        r = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        out = Image.new("RGB", (tw, th), "white")
        out.paste(r, ((tw - r.width) // 2, (th - r.height) // 2))
        out.save(dst, "JPEG", quality=93)
        return dst
    s = max(tw / im.width, th / im.height)
    r = im.resize((max(tw, round(im.width * s)), max(th, round(im.height * s))), Image.LANCZOS)
    x, y = smart_offset(r, tw, th, focus)     # cắt vào chỗ AI khoanh / có người thay vì luôn cắt giữa
    out = r.crop((x, y, x + tw, y + th))
    out.save(dst, "JPEG", quality=93)
    return dst


# ------------------------------------------------------------------ 🎥 lia máy (ảnh ngang trên bố cục tràn màn)
PAN_SCALE = 2          # ảnh dải chuẩn bị ở 2x → lia mượt (mỗi bước nửa điểm ảnh)
PAN_SPEED = 260        # cảnh rộng: tối đa ~260 điểm ảnh / giây (khung 1080) → người xem kịp nhìn
PAN_SPEED_PEOPLE = 420  # lia từ người này sang người kia: cho nhanh hơn để tới được cả 2 người
PAN_MIN = 0.10         # quãng lia ngắn hơn 10% bề ngang khung → không đáng lia, cắt tràn như cũ


def is_full(g: dict) -> bool:
    """Bố cục ảnh phủ kín màn hình dọc (Tràn màn hình, Sa bàn, Dừng hình, Bản đồ)."""
    return g.get("w") == W and g.get("h") == H and not g.get("still") and not g.get("illust_fit")


def pan_plan(src: Path, dur: float, focus=None, fit: str = "", flip: bool = False) -> tuple[float, float] | None:
    """Ảnh ngang bị cắt dọc sẽ mất chi tiết → lia máy từ chỗ này sang chỗ kia thay vì cắt.
    Trả về (x đầu, x cuối) theo tỉ lệ 0–1 của quãng lia được (0 = sát trái, 1 = sát phải), hoặc None = cắt tràn như cũ.
    - ảnh dọc / gần vuông, hoặc bạn chọn "cắt tràn" → None
    - AI đã khoanh chỗ cần giữ: vừa khung → cắt; rộng hơn khung → lia từ đầu này sang đầu kia vùng đó
    - có mặt người: các mặt vừa 1 khung → cắt; rải rộng → lia từ mặt bên trái sang mặt bên phải
    - không có mặt (cảnh rộng: sân, khán đài, pha bóng) → lia qua giữa ảnh"""
    if fit == "fill":
        return None
    try:
        im = _on_white(Image.open(src))
    except Exception:  # noqa: BLE001
        return None
    w, h = im.size
    if w / max(h, 1) < (1.0 if fit == "pan" else 1.15):
        return None
    cw = h * W / H                        # bề ngang khung dọc tính theo điểm ảnh của ảnh gốc
    room = w - cw                         # quãng lia được
    if room < cw * PAN_MIN:
        return None
    span = None
    try:
        x0, _, x1, _ = (float(v) for v in focus)
        if 0 <= x0 < x1 <= 1.001:
            span = (x0 * w, x1 * w)
    except Exception:  # noqa: BLE001
        pass
    if span is None:
        from .face import main_faces
        faces = main_faces(im)
        if faces:
            span = (min(f[0] for f in faces), max(f[0] + f[2] for f in faces))
            if len(faces) > 1:            # tâm mặt trái nhất → tâm mặt phải nhất
                span = (min(f[0] + f[2] / 2 for f in faces) - cw * 0.3, max(f[0] + f[2] / 2 for f in faces) + cw * 0.3)
    if span is not None and fit != "pan" and span[1] - span[0] <= cw * 0.9:
        return None                       # chỗ quan trọng vừa 1 khung → cắt tràn giữ trọn
    people = span is not None
    if span is None:
        span = (0.0, float(w))
    a = min(max(0.0, span[0]), room)      # mép trái khung lúc đầu / lúc cuối
    b = min(max(0.0, span[1] - cw), room)
    if b < a:
        a = b = (a + b) / 2
    cap = (PAN_SPEED_PEOPLE if people else PAN_SPEED) * max(dur, 0.5) * h / H     # không lia nhanh quá
    if b - a > cap:
        mid = (a + b) / 2
        a, b = mid - cap / 2, mid + cap / 2
    if b - a < cw * PAN_MIN:
        if fit != "pan":
            return None
        mid = min(max((a + b) / 2, cw * PAN_MIN / 2), room - cw * PAN_MIN / 2)
        a, b = mid - cw * PAN_MIN / 2, mid + cw * PAN_MIN / 2
    a, b = a / room, b / room
    return (b, a) if flip else (a, b)


def pan_part(src: Path, plan: tuple[float, float], dur: float, out: Path, g: dict, tmp: Path, sticker=None) -> None:
    """Dựng đoạn lia máy: ảnh phóng cho kín chiều cao màn hình, khung dọc trượt ngang (chậm dần ở 2 đầu)."""
    n = max(2, round(dur * FPS))
    im = _on_white(Image.open(src))
    sh = H * PAN_SCALE
    sw = max(W * PAN_SCALE, round(im.width * sh / im.height))
    im.resize((sw, sh), Image.LANCZOS).save(tmp, "JPEG", quality=92)
    room = sw - W * PAN_SCALE
    a, b = plan[0] * room, plan[1] * room
    p = f"min(1,t/{max(dur, 0.1):.3f})"
    x = f"{a:.1f}+({b - a:.1f})*(3*pow({p},2)-2*pow({p},3))"
    extra_in, st_fc = _sticker_fc(sticker)
    fc = (f"[0:v]crop={W * PAN_SCALE}:{sh}:'{x}':0,scale={W}:{H},fps={FPS},setsar=1[m0];" + st_fc + compose(g, n))
    run([ffmpeg_bin(), "-v", "error", "-y", "-framerate", str(FPS), "-loop", "1", "-t", f"{dur + 0.5:.3f}", "-i", str(tmp),
         *extra_in, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n), "-r", str(FPS), *venc(False), "-an", str(out)])


def prepare_split(src1: Path, src2: Path, dst: Path, g: dict) -> Path:
    """2 ảnh đặt cạnh nhau (so sánh 2 người), mỗi nửa được cắt thông minh vào người."""
    gap = 6
    half = dict(g, w=(g["w"] - gap) // 2)
    a = Image.open(prepare_image(src1, dst.with_name(dst.stem + "_a.jpg"), half))
    b = Image.open(prepare_image(src2, dst.with_name(dst.stem + "_b.jpg"), half))
    out = Image.new("RGB", (g["w"] * ZOOM_SCALE, g["h"] * ZOOM_SCALE), "black")
    out.paste(a, (0, 0))
    out.paste(b, (out.width - b.width, 0))
    out.save(dst, "JPEG", quality=93)
    return dst


def compose(g: dict, n: int) -> str:
    """[m] (khung media) → đặt lên nền màu của bố cục → [v]. Tiểu sử: viền trắng + rơi nhẹ, nghiêng."""
    f = g["frame"]
    pre, lab = "", "m"
    x, y = g["x"] - f, g["y"] - f
    if f:
        pre += f"[{lab}]pad=iw+{2 * f}:ih+{2 * f}:{f}:{f}:{g.get('frame_color', 'white')}[mf];"
        lab = "mf"
    if g["drop"]:
        pre += f"[{lab}]rotate=a='-0.035*max(0,1-t/0.35)':c={g['bg']}:ow=iw:oh=ih[mr];"
        lab = "mr"
        ypos = f"'{y}-28*max(0,1-t/0.35)'"
    else:
        ypos = str(y)
    if g.get("blur"):     # 🌫️ nền mờ: phóng chính khung media kín 1080×1920, làm mờ + tối nhẹ
        pre += (f"[{lab}]split[mk][mb];[mb]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"boxblur=28:3,eq=brightness=-0.06:saturation=0.9,setsar=1[bg];")
        return pre + f"[bg][mk]overlay={x}:{ypos}:shortest=1:eval=frame,format=yuv420p[v]"
    return (pre + f"color={g['bg']}:s={W}x{H}:r={FPS}:d={n / FPS + 1:.3f}[bg];"
            f"[bg][{lab}]overlay={x}:{ypos}:shortest=1:eval=frame,format=yuv420p[v]")


def _sticker_fc(sticker, src_label: str = "m0") -> tuple[list[str], str]:
    """Phủ sticker (đứng yên, hiện dần sau 0.3s) lên khung media. Trả về (tham số input thêm, đoạn filter → [m])."""
    if not sticker:
        return [], f"[{src_label}]null[m];"
    f, x, y = sticker
    return (["-framerate", str(FPS), "-loop", "1", "-i", str(f)],
            f"[1:v]format=rgba,fade=in:st=0.3:d=0.25:alpha=1[st];[{src_label}][st]overlay={x}:{y}:shortest=1[m];")


def image_part(img: Path, dur: float, out: Path, variant: int, g: dict, sticker=None) -> None:
    n = max(2, round(dur * FPS))
    N = n - 1
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = [
        (f"1+0.08*on/{N}", cx, cy),                 # zoom vào
        (f"1.08-0.08*on/{N}", cx, cy),              # zoom ra
        ("1.06", f"(iw-iw/zoom)*on/{N}", cy),       # lia trái → phải
        (f"1+0.08*on/{N}", cx, cy),                 # zoom vào
        ("1.06", f"(iw-iw/zoom)*(1-on/{N})", cy),   # lia phải → trái
        (f"1.08-0.08*on/{N}", cx, cy),              # zoom ra
    ][variant % 6]
    if not load_settings().get("image_zoom") or g.get("still"):
        z, x, y = "1", "0", "0"   # ảnh đứng yên, hiện trọn vẹn (giống video mẫu)
    extra_in, st_fc = _sticker_fc(sticker)
    fc = (f"[0:v]zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={g['w']}x{g['h']}:fps={FPS},setsar=1[m0];"
          + st_fc + compose(g, n))
    run([ffmpeg_bin(), "-v", "error", "-y", "-i", str(img), *extra_in, "-filter_complex", fc, "-map", "[v]",
         "-frames:v", str(n), "-r", str(FPS), *venc(False), "-an", str(out)])


# ------------------------------------------------------------------ video
def _sync_cuts(s: dict, D: float, n: int) -> list[float]:
    """Lịch sử: đổi ảnh ĐÚNG lúc đổi cụm sub (như video mẫu) – chọn các mốc đổi sub gần nhất với mốc chia đều.
    Thời điểm từng cụm sub tính giống build_ass (theo số chữ)."""
    even = [D / n] * n
    chunks = [MK.strip(c).replace("\n", "").replace(" ", "") for c in s.get("chunks", []) if MK.strip(c).strip()]
    if n <= 1 or len(chunks) < 2:
        return even
    speech = max(0.3, float(s["duration"]) - 0.18)
    tot = sum(max(1, len(c)) for c in chunks)
    marks, acc = [], 0.0
    for c in chunks[:-1]:
        acc += speech * max(1, len(c)) / tot
        marks.append(acc)
    cuts, last = [], 0.0
    for i in range(1, n):
        target = D * i / n
        ok = [m for m in marks if m > last + 1.0 and m < D - 1.0 * (n - i)]   # mỗi ảnh ít nhất ~1 giây
        if not ok:
            return even
        m = min(ok, key=lambda x: abs(x - target))
        if abs(m - target) > D / n * 0.6:     # mốc sub quá xa mốc chia đều → giữ chia đều cho ảnh này
            m = target
        cuts.append(m)
        last = m
    edges = [0.0] + cuts + [D]
    return [b - a for a, b in zip(edges, edges[1:])]


def video_part(src: Path, start: float, dur: float, out: Path, g: dict, sticker=None,
               crop: dict | None = None) -> None:
    n = max(2, round(dur * FPS))
    from .highlight import video_size
    w, h = video_size(src)
    if not w:
        w, h = 1920, 1080
    box = f"{g['w']}:{g['h']}"
    pre = ""
    if crop:   # ✂️ bạn đã chọn vùng giữ lại (bỏ logo, chữ, viền đen…)
        cw, ch = float(crop.get("w", 1)), float(crop.get("h", 1))
        cx, cy = float(crop.get("x", 0)), float(crop.get("y", 0))
        pre = f"crop=trunc(iw*{cw:.4f}/2)*2:trunc(ih*{ch:.4f}/2)*2:trunc(iw*{cx:.4f}):trunc(ih*{cy:.4f}),"
        w, h = w * cw, h * ch
    if w / max(h, 1) >= (g['w'] / g['h']) * 0.8:
        media = (f"[0:v]{pre}fps={FPS},scale={box}:force_original_aspect_ratio=increase,"
                 f"crop={box},setsar=1,tpad=stop_mode=clone:stop_duration={dur + 1:.2f}[m0];")
    else:  # video dọc (link TikTok bạn dán) → đặt giữa khung, nền trắng, không làm mờ
        media = (f"[0:v]{pre}fps={FPS},scale={box}:force_original_aspect_ratio=decrease,"
                 f"pad={box}:(ow-iw)/2:(oh-ih)/2:{g['bg']},setsar=1,"
                 f"tpad=stop_mode=clone:stop_duration={dur + 1:.2f}[m0];")
    extra_in, st_fc = _sticker_fc(sticker)
    fc = media + st_fc + compose(g, n)
    run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{dur + 0.5:.3f}", "-i", str(src),
         *extra_in, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(n), "-r", str(FPS), *venc(False), "-an",
         str(out)])


def _bgm_track(path: Path, sr: int, n: int) -> np.ndarray:
    """Giải mã nhạc nền → stereo, lặp cho đủ độ dài, fade vào 0.5s / fade ra 2s."""
    raw = subprocess.run([ffmpeg_bin(), "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(sr),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    b = np.nan_to_num(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2))
    if len(b) < sr // 2:
        raise RuntimeError("file nhạc quá ngắn")
    if len(b) < n:   # nối vòng: đan chéo 1 giây để chỗ nối không bị giật / hở
        xf = min(sr, len(b) // 4)
        ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
        out = b.copy()
        while len(out) < n:
            out = np.concatenate([out[:-xf], out[-xf:] * (1 - ramp) + b[:xf] * ramp, b[xf:]])
        b = out
    b = b[:n].copy()
    fi, fo = min(n, int(sr * 0.5)), min(n, int(sr * 2))
    b[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
    b[n - fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    return b


def _check_gaps(final: Path, mix: np.ndarray, sr: int, log, total: float) -> None:
    """So sánh tiếng trong video xuất ra với bản trộn: báo chỗ nào bị mất tiếng (để dễ tìm lỗi)."""
    try:
        raw = subprocess.run([ffmpeg_bin(), "-v", "error", "-i", str(final), "-ac", "1", "-ar", str(sr),
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
    except Exception:  # noqa: BLE001
        return
    out = np.frombuffer(raw, dtype=np.float32)
    ref = mix.mean(axis=1)
    if len(out) < len(ref):          # âm thanh kết thúc sớm hơn hình → coi phần thiếu là mất tiếng
        out = np.concatenate([out, np.zeros(len(ref) - len(out), dtype=np.float32)])
    try:
        adur = float(subprocess.run([ffprobe_bin(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                                     "stream=duration", "-of", "csv=p=0", str(final)],
                                    capture_output=True, text=True).stdout.strip() or 0)
        if adur and adur < total - 0.3:
            log(f"  ⚠️ luồng âm thanh chỉ dài {adur:.1f}s trong khi video {total:.1f}s")
    except Exception:  # noqa: BLE001
        pass
    w = int(sr * 0.25)
    n = len(ref) // w
    if n == 0:
        return
    r_out = np.sqrt((out[: n * w].reshape(n, w) ** 2).mean(1))
    r_ref = np.sqrt((ref[: n * w].reshape(n, w) ** 2).mean(1))
    lost = (r_ref > 0.01) & (r_out < 0.002)
    spans, i = [], 0
    while i < n:
        if lost[i]:
            j = i
            while j < n and lost[j]:
                j += 1
            if j - i >= 2:
                spans.append(f"{i * 0.25:.1f}–{j * 0.25:.1f}s")
            i = j
        else:
            i += 1
    if spans:
        log(f"  ⚠️ video xuất ra bị mất tiếng ở: {', '.join(spans[:10])} (bản trộn có tiếng) – gửi dòng này cho mình nhé")
    else:
        log("  ✓ Đã kiểm tra: âm thanh video xuất ra liền mạch, không bị mất đoạn nào")


def _clean_render_dir(rdir: Path, log) -> None:
    """Xóa file của lần xuất trước. Trên Windows, video đang mở (khung xem trong tool, trình phát…) bị khóa
    → không xóa được thì bỏ qua file đó thay vì báo lỗi dừng cả quá trình."""
    rdir.mkdir(parents=True, exist_ok=True)
    locked = []
    for f in sorted(rdir.rglob("*"), key=lambda x: -len(x.parts)):
        try:
            f.rmdir() if f.is_dir() else f.unlink()
        except OSError:
            if f.is_file():
                locked.append(f.name)
    if locked:
        log(f"  (video cũ đang được mở nên chưa xóa được: {', '.join(locked[:3])} → bản mới sẽ lưu tên khác)")


def blank_part(dur: float, out: Path, g: dict | None = None) -> None:
    n = max(2, round(dur * FPS))
    bg = (g or {}).get("bg", "white")
    run([ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", f"color={bg}:s={W}x{H}:r={FPS}",
         "-frames:v", str(n), *venc(False), str(out)])


# ------------------------------------------------------------------ sub
def ass_time(t: float) -> str:
    cs = int(round(max(0, t) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ass_escape(s: str) -> str:
    return s.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\n", "\\N")


def auto_wrap(chunk: str, maxlen: int = 11) -> str:
    """Tự xuống dòng nếu chunk chưa có dấu xuống dòng.
    Tiếng Hàn (có dấu cách): ngắt giữa các từ. Tiếng Nhật: ngắt theo số ký tự."""
    if LG.is_latin(MK.strip(chunk)):       # Anh / Pháp / Đức: ~13 ký tự (≈900px ở cỡ 124), luôn ngắt giữa các từ
        lim = 13
        out = []
        for line in chunk.split("\n"):
            if len(MK.strip(line)) <= lim:
                out.append(line)
                continue
            cur = ""
            for word in line.split():
                if cur and len(MK.strip(cur)) + 1 + len(MK.strip(word)) > lim:
                    out.append(cur)
                    cur = word
                else:
                    cur = f"{cur} {word}".strip()
            if cur:
                out.append(cur)
        return "\n".join(out)
    if "\n" in chunk or len(MK.strip(chunk)) <= maxlen:
        return chunk
    if " " in chunk.strip():
        maxlen = 12
        lines, cur = [], ""
        for word in chunk.split():
            if cur and len(cur) + 1 + len(word) > maxlen:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        if cur:
            lines.append(cur)
        return "\n".join(lines)
    lines, cur = [], ""
    for ch in chunk:
        cur += ch
        if len(cur) >= maxlen and ch not in "」』）、。！？":
            lines.append(cur)
            cur = ""
    if cur:
        if len(cur) <= 2 and lines:
            lines[-1] += cur
        else:
            lines.append(cur)
    return "\n".join(lines)


def build_ass(scenes: list[dict], starts: list[float], out: Path, extra_rows: list | None = None,
              style: dict | None = None, outline: int = 0, font_override: tuple | None = None) -> None:
    """style (đua ngựa): cỡ chữ / vị trí riêng + chữ ĐỎ / TO theo ký hiệu 〔〕【】《》."""
    st = load_settings()
    font, size = st.get("subtitle_font"), int(st.get("subtitle_size", 124))
    if font_override and font_override[0]:      # 🔤 sub chữ Latin: Montserrat Black, nhỏ hơn chút
        font, size = font_override[0], int(size * font_override[1])
    lh = size * SUB_LINE_SPACING
    L = layout()
    big = int(size * 1.3)
    if style:
        size, big = style["size"], style["big"]
        L = {"sub_top": style["sub_top"], "sub_bottom": style["sub_bottom"]}

    def pitch(has_big: bool) -> float:
        if style:
            return (big if has_big else size) * style["pitch"]
        return lh * (big / size if has_big else 1)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Top,{font},{size},&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,2,0,1,{outline},0,2,20,20,0,1
Style: Bottom,{font},{size},&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,2,0,1,{outline},0,8,20,20,0,1
{LAY.STYLE_D.format(font=font)}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for sc, t0 in zip(scenes, starts):
        chunks = [auto_wrap(c.strip(), (style or {}).get("wrap", 11))
                  for c in sc.get("chunks", []) if MK.strip(c).strip()]
        if not chunks:
            continue
        speech = max(0.3, float(sc["duration"]) - 0.18)
        weights = [max(1, len(MK.strip(c).replace("\n", "").replace(" ", ""))) for c in chunks]
        tot = sum(weights)
        bounds, acc = [], t0
        for wgt in weights:
            bounds.append((acc, acc + speech * wgt / tot))
            acc += speech * wgt / tot
        end_scene = t0 + float(sc["duration"])
        if style and style.get("below_only"):
            # lịch sử: mỗi lần 1 cụm, chỉ ở dưới khung, đổi theo từng câu đọc
            for i, chunk in enumerate(chunks):
                a1 = bounds[i][1] if i < len(chunks) - 1 else end_scene
                y = L['sub_bottom']
                for text, has_big in MK.to_ass_lines(chunk, size, big, ass_escape, W):
                    ev.append(f"Dialogue: 0,{ass_time(bounds[i][0])},{ass_time(a1)},Bottom,,0,0,0,,"
                              f"{{\\pos({W // 2},{y:.0f})}}{text}")
                    y += pitch(has_big)
            continue
        # cặp (trên, dưới): chunk lẻ ở trên, chunk chẵn hiện thêm ở dưới
        for i in range(0, len(chunks), 2):
            a0 = bounds[i][0]
            last = min(i + 1, len(chunks) - 1)
            a1 = bounds[last][1] if last < len(chunks) - 1 else end_scene
            # mỗi dòng là 1 sự kiện riêng để tự kiểm soát khoảng cách dòng
            # (dòng trên: canh chân dòng, xếp ngược lên; dòng dưới: canh đỉnh dòng, xếp xuống)
            lines = MK.to_ass_lines(chunks[i], size, big, ass_escape, W)
            y = L['sub_top']
            for k in range(len(lines) - 1, -1, -1):
                text, has_big = lines[k]
                ev.append(f"Dialogue: 0,{ass_time(a0)},{ass_time(a1)},Top,,0,0,0,,"
                          f"{{\\pos({W // 2},{y:.0f})}}{text}")
                y -= pitch(has_big)      # dòng canh chân → dòng trên nằm cách đúng chiều cao dòng này
            if i + 1 < len(chunks):
                y = L['sub_bottom']
                for text, has_big in MK.to_ass_lines(chunks[i + 1], size, big, ass_escape, W):
                    ev.append(f"Dialogue: 0,{ass_time(bounds[i + 1][0])},{ass_time(a1)},Bottom,,0,0,0,,"
                              f"{{\\pos({W // 2},{y:.0f})}}{text}")
                    y += pitch(has_big)
    rows = LAY.first_frame_rows((extra_rows or []) + ev)      # 🎯 khung 0,0 s có sẵn chữ (không hiện dần)
    out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ main
def render(pid: str, log) -> None:
    import soundfile as sf

    p = P.load(pid)
    base = P.pdir(pid)
    rdir = base / "render"
    _clean_render_dir(rdir, log)
    scenes = p["scenes"]
    missing = [s["id"] for s in scenes if not s.get("audio") or not (base / s["audio"]).exists()]
    if missing:
        raise RuntimeError(f"Các cảnh chưa có giọng đọc: {', '.join(missing)}")
    lay = LAY.resolve(p)
    if lay == "analysis":                    # 🔍 dừng hình phân tích: AI xem ảnh chọn lúc dừng + chỗ vẽ (nếu chưa có)
        from . import analysis as A
        try:
            if A.locate(pid, log):
                p = P.load(pid)
                scenes = p["scenes"]
        except Exception as e:  # noqa: BLE001
            log(f"  🔍 tìm chỗ vẽ lỗi: {str(e)[:120]} → dừng hình không có hình vẽ ở cảnh đó")
    if lay == "drama":
        try:
            from .marks import locate_marks
            if locate_marks(pid, log):
                p = P.load(pid)
                scenes = p["scenes"]
        except Exception as e:  # noqa: BLE001
            log(f"  🎯 khoanh vùng lỗi: {str(e)[:120]} → xuất video không có dấu khoanh ở cảnh đó")
    sport = LAY.sport_variant(p, lay)
    if LAY.is_light(p):
        log("Idol / K-pop → dùng nền trắng")
    g = LAY.geometry(lay, sport, light=LAY.is_light(p))
    if LAY.blur_bg(p, lay):
        g["blur"] = True
        log("🌫️ Nền mờ (thay cho nền trắng)")
    log(f"Bộ mã hóa video: {encoder()} · bố cục: {lay}")
    jplan, jcard, tplan, dplan = [], None, [], []
    if lay == "dohyo":                       # ⚪ võ đài sumo: cảnh có "bout" → vẽ võ đài
        from . import dohyo as DH
        dplan = DH.plan(scenes, p.get("screen") or {})
        n_d = sum(1 for x in dplan if x)
        log(f"⚪ Võ đài sumo: {n_d} cảnh võ đài · kỹ thuật thắng {DH.clean_screen(p.get('screen')).get('kimarite') or '?'}"
            + (" (vẽ võ đài mất thêm vài phút)" if n_d else " – chưa có cảnh nào có dữ liệu võ đài → toàn bộ là ảnh toàn màn hình"))
    if lay == "tactics":                     # 🏟️ sa bàn chiến thuật: cảnh có "board" → vẽ sa bàn
        from . import tactics as T
        tplan = T.plan(scenes, p.get("sport") or "")
        n_b = sum(1 for x in tplan if x)
        log(f"🏟️ Sa bàn chiến thuật ({'bóng chày' if p.get('sport') == 'baseball' else 'bóng đá'}): {n_b} cảnh sa bàn"
            + (" (vẽ sa bàn mất thêm vài phút)" if n_b else " – chưa có cảnh nào có sa bàn → toàn bộ là ảnh toàn màn hình"))
    if lay == "journey":                     # 🗺️ bản đồ hành trình: cảnh có địa điểm → dựng bản đồ thật
        from . import journey as J
        jplan = J.plan(scenes)
        n_map = sum(1 for x in jplan if x)
        if n_map:
            log(f"🗺️ Bản đồ hành trình: {n_map} cảnh bản đồ · tổng {int(next(x for x in jplan if x)['total']):,} km"
                " (dựng bản đồ mất thêm vài phút)")
        else:
            log("🗺️ Chưa có cảnh nào có địa điểm (map_place / tọa độ) → toàn bộ là ảnh toàn màn hình")

    # 1) ghép giọng đọc
    from . import audio_check as AC
    from .languages import est_seconds
    audios, sr, t_at = [], None, 0.0
    for s in scenes:
        a, asr = sf.read(base / s["audio"], dtype="float32")
        sr = sr or asr
        bad = AC.problem(a, asr, est_seconds(P.scene_plain_text(s)), 0.25)
        if bad:
            log(f"  ⚠️ giọng cảnh {s['id']} (giây {t_at:.0f} của video): {bad}"
                f" → nên vào bước Giọng đọc, đọc lại cảnh này")
        t_at += len(a) / asr
        a = AC.resample(AC.level(a, asr), asr, sr)   # mọi cảnh to đều nhau, cùng tần số mẫu
        audios.append(a)
        s["duration"] = len(a) / sr
    narration = np.concatenate(audios + [np.zeros(int(sr * 0.6), dtype=np.float32)])
    sf.write(rdir / "narration.wav", narration, sr)
    total = len(narration) / sr

    # 2) từng phần hình
    parts, starts, t = [], [], 0.0
    n_pan = 0
    topped: dict = {}
    variant = random.randint(0, 3)
    for si, s in enumerate(scenes):
        starts.append(t)
        D = float(s["duration"]) + (0.6 if si == len(scenes) - 1 else 0)
        items = s.get("items") or []
        log(f"Dựng cảnh {s['id']} ({D:.1f}s)", 0.05 + 0.75 * si / len(scenes))
        if jplan and jplan[si]:
            pieces = [("map", jplan[si], D)]
        elif tplan and tplan[si]:
            pieces = [("board", tplan[si], D)]
        elif dplan and dplan[si]:
            pieces = [("bout", dplan[si], D)]
        elif lay == "analysis" and A.scene_kind(s):
            pieces = [(A.scene_kind(s), s, D)]
        elif not items:
            pieces = [("blank", None, D)]
        elif items[0]["kind"] == "video":
            # cảnh video dài → cắt thành nhiều đoạn hay (~3 giây/đoạn) từ các đoạn ứng viên
            clips = [items[0]] + ([] if s.get("picked") is not False else   # bạn đã chọn đoạn → chỉ dùng đoạn đó
                                  [c for c in (s.get("candidates") or [])
                                   if c.get("kind") == "video" and c is not items[0]
                                   and (c.get("file"), c.get("start")) != (items[0].get("file"), items[0].get("start"))])
            k = max(1, min(len(clips), round(D / switch_sec(p))))
            pieces = [("video", clips[i], D / k) for i in range(k)]
        elif lay == "korea" and s.get("split") and len(items) >= 2 and items[1]["kind"] == "image":
            pieces = [("split", (items[0], items[1]), D)]   # so sánh 2 người: chia đôi khung
        else:
            imgs = [it for it in items if it["kind"] == "image"]
            k = n_images_for(D, switch_sec(p))
            if s.get("picked") is False and len(imgs) < k:
                # tool tự chọn (bạn chưa đụng tới cảnh này): giọng đọc dài hơn dự tính → chọn thêm ảnh khác
                # trong danh sách ứng viên, và LƯU LẠI để giao diện hiện đúng những ảnh có trong video
                seen = {it["file"] for it in imgs}
                for c in s.get("candidates") or []:
                    if len(imgs) >= k:
                        break
                    if (c.get("kind") == "image" and not c.get("rejected") and c["file"] not in seen
                            and (base / c["file"]).exists()):
                        imgs.append(c)
                        seen.add(c["file"])
                topped[s["id"]] = list(imgs)
            elif len(imgs) < k:
                # BẠN ĐÃ CHỌN ẢNH (hoặc dự án cũ) → dùng đúng và chỉ những ảnh đang được chọn.
                log(f"  {s['id']}: dùng {len(imgs)} ảnh đang được chọn → mỗi ảnh {D / len(imgs):.1f}s")
            baseball_first = si == 0 and lay == "sports" and p.get("sport") == "baseball" and len(imgs) > 1 and D > 3.6
            if si == 0 and not baseball_first and (lay == "fullscreen" or (lay == "sports" and sport != "history")):
                imgs = imgs[:1]     # cảnh đầu: 1 ảnh đứng yên đúng thời đó + nhãn năm (người xem kịp đọc)
            if baseball_first:
                # bóng chày: số liệu TikTok cho thấy người xem bỏ nhiều nhất ở giây 6–9 → ảnh đứng yên của cảnh đầu
                # chỉ giữ 3 giây (đủ đọc nhãn năm), sau đó đổi ảnh như bình thường
                rest = imgs[1:max(2, n_images_for(D - 3.0, switch_sec(p)) + 1)]
                durs = [3.0] + [(D - 3.0) / len(rest)] * len(rest)
                imgs = imgs[:1] + rest
            elif sport == "history":
                durs = _sync_cuts(s, D, len(imgs))
            else:
                durs = [D / len(imgs)] * len(imgs)
            pieces = [("image", it, dd) for it, dd in zip(imgs, durs)]
        # sticker (hình minh họa) của cảnh: hiện ở mảnh đầu tiên của cảnh
        stk = None
        if s.get("sticker"):
            from . import stickers as STK
            stk = STK.overlay(s["sticker"], s.get("sticker_pos", ""), g, seed=si)
            if stk is None:
                log(f"  (không tải được hình minh họa {s['sticker']} cho {s['id']} – bỏ qua)")
        for pi, (kind, it, d) in enumerate(pieces):
            out = rdir / f"part_{len(parts):03d}.mp4"
            sticker = stk if pi == 0 else None
            try:
                if kind == "freeze":
                    A.freeze_part(base, it, d, out, venc(False))
                elif kind == "slow":
                    A.slow_part(base, it, d, out, venc(False), p.get("lang") or "ja")
                elif kind == "summary":
                    A.summary_part(A.summary_bg(base, it, rdir), it, d, out, venc(False))
                elif kind == "bout":
                    DH.bout_part(it, d, out, str((p.get("screen") or {}).get("title") or ""), p.get("lang") or "ja", venc(False))
                elif kind == "board":
                    scr = p.get("screen") or {}
                    T.board_part(it, d, out, str(scr.get("title") or ""), p.get("lang") or "ja",
                                 (str(scr.get("team_a") or "")[:16], str(scr.get("team_b") or "")[:16]), venc(False))
                elif kind == "map":
                    card = (J.card_image(base / items[0]["file"])
                            if items and items[0].get("kind") == "image" and items[0].get("file") else None)
                    J.map_part(it, d, out, str((p.get("screen") or {}).get("title") or ""), p.get("lang") or "ja",
                               card, jcard, venc(False))
                    jcard = card or jcard
                elif kind == "image" and is_full(g) and not (si == 0 and pi == 0 and lay == "fullscreen") \
                        and (plan := pan_plan(base / it["file"], d, it.get("focus"), s.get("fit") or "", variant % 2 == 1)):
                    pan_part(base / it["file"], plan, d, out, g, rdir / f"pan_{len(parts):03d}.jpg", sticker)
                    n_pan += 1
                    variant += 1
                elif kind == "image":
                    prep = prepare_image(base / it["file"], rdir / f"img_{len(parts):03d}.jpg", g, it.get("focus"))
                    first_still = si == 0 and pi == 0 and (lay == "fullscreen" or (lay == "sports" and sport != "history"))   # cảnh đầu: ảnh đứng yên
                    image_part(prep, d, out, variant, dict(g, still=True) if first_still else g, sticker)
                    variant += 1
                elif kind == "split":
                    prep = prepare_split(base / it[0]["file"], base / it[1]["file"], rdir / f"img_{len(parts):03d}.jpg", g)
                    image_part(prep, d, out, variant, g)
                    variant += 1
                elif kind == "video":
                    video_part(base / it["file"], float(it.get("start", 0)), d, out, g, sticker, it.get("crop"))
                else:
                    blank_part(d, out, g)
            except Exception as e:  # noqa: BLE001
                log(f"  ⚠️ lỗi dựng {s['id']}: {e} → để trống")
                blank_part(d, out, g)
            parts.append(out)
        t += float(s["duration"])

    if n_pan:
        log(f"🎥 Lia máy {n_pan} ảnh ngang (thay vì cắt mất 2 bên)")
    if topped:
        def _save_items(pp):
            for sc in pp["scenes"]:
                if sc["id"] in topped:
                    sc["items"] = topped[sc["id"]]
        P.update(pid, _save_items)

    lst = rdir / "parts.txt"
    lst.write_text("".join(f"file '{x.name}'\n" for x in parts), encoding="utf-8")
    run([ffmpeg_bin(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "parts.txt",
         "-c", "copy", "video.mp4"], cwd=rdir)

    # 3) sub + chữ/hiệu ứng của bố cục
    if lay == "sports":
        extra = LAY.sport_rows(sport, p, scenes, starts, total, g) if sport else []
        if sport not in ("history", "horse"):
            extra = extra + LAY.era_rows(scenes, starts, total, g)   # nhãn năm to ở cảnh đầu
        extra = extra + LAY.cover_rows(scenes, starts, total, g, p.get("lang") or "ja")      # 🎯 chữ to ảnh mở đầu (VD 年俸40億円)
        build_ass(scenes, starts, rdir / "subs.ass", extra, LAY.SUB_STYLES.get(sport),
                  outline=7 if g.get("blur") else 0,     # nền mờ: chữ đen viền trắng cho dễ đọc
                  font_override=LG.sub_font(p.get("lang"), log))
    else:
        LAY.build_ass(lay, p, scenes, starts, total, rdir / "subs.ass")

    # 4) trộn nhạc nền + chèn sub + xuất
    log("Chèn sub, trộn nhạc nền và xuất video cuối...", 0.85)
    rel = rdir.relative_to(ROOT).as_posix()
    fonts_rel = FONTS.relative_to(ROOT).as_posix()
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-i", f"{rel}/video.mp4", "-i", f"{rel}/mix.wav"]
    from .bgm_gen import resolve as resolve_bgm
    bgm = p.get("bgm", {})
    bgm_name = resolve_bgm(p)
    bgm_file = BGM / bgm_name if bgm_name else None
    if bgm_name:
        log(f"Nhạc nền: {bgm_name}")
    # Trộn giọng + nhạc nền ngay trong Python (lặp nhạc chính xác từng mẫu, không bị hở khi nối vòng)
    mix = np.repeat(narration[:, None], 2, axis=1)
    if bgm_file and bgm_file.exists():
        vol = float(bgm.get("volume", 0.15))
        try:
            mix = mix + vol * _bgm_track(bgm_file, sr, len(narration))
        except Exception as e:  # noqa: BLE001
            log(f"  ⚠️ không đọc được nhạc nền ({e}) → xuất không nhạc nền")
    # âm lượng chuẩn -14 LUFS như video trên TikTok – tự tính, KHÔNG dùng loudnorm của FFmpeg
    # (một số bản FFmpeg trên Windows làm cụt mấy giây âm thanh cuối khi dùng loudnorm)
    mix = AC.normalize_lufs(mix, sr)
    sf.write(rdir / "mix.wav", mix, sr, subtype="FLOAT")
    fc = f"[0:v]ass={rel}/subs.ass:fontsdir={fonts_rel}[v]"
    safe_title = re.sub(r'[\\/:*?"<>|]+', "_", p.get("title") or p["id"])[:60].strip() or p["id"]
    final_rel = f"{rel}/{safe_title}.mp4"
    k = 2
    while (ROOT / final_rel).exists():     # bản cũ đang mở (Windows khóa file) → lưu tên mới, không ghi đè
        final_rel = f"{rel}/{safe_title} ({k}).mp4"
        k += 1
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "1:a", *venc(True), "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}",
            "-movflags", "+faststart", final_rel]
    run(cmd, cwd=ROOT)
    _check_gaps(ROOT / final_rel, mix, sr, log, total)
    from .cleanup import temp_files
    temp_files(rdir)              # 🧹 file tạm: hình không tiếng, âm thanh thô, từng mảnh
    out_rel = Path(final_rel).relative_to(base.relative_to(ROOT)).as_posix()
    P.update(pid, lambda pp: pp.update(output=out_rel, rendered_at=time.time()))   # rendered_at: xuất lại sau khi bạn 👀 xem → bỏ dấu
    log(f"Đã xuất: projects/{pid}/{out_rel} ({total:.1f}s)", 1.0)
