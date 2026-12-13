"""🎯 AI khoanh vùng (kiểu ⚡ sự cố / kịch tính trên sân).

Claude ghi ở mỗi cảnh cần khoanh cái gì ("mark": circle / arrow / question, "mark_target": "ボール", "主審"…).
Bước này lấy ĐÚNG khung hình sẽ hiện trong video (cùng cách cắt / phóng như lúc xuất), kẻ lưới tọa độ mờ cho dễ định vị,
rồi hỏi AI xem ảnh (Antigravity / Gemini / Claude – theo Cài đặt) đối tượng nằm ở đâu. Kết quả lưu ở scene["mark_pos"]
(tọa độ 0–1 trong khung), lúc xuất video vẽ vòng tròn vàng / mũi tên đỏ / dấu ? đỏ đúng chỗ.
Đổi ảnh / đoạn video / vùng cắt → vị trí cũ không còn đúng → tự tìm lại.
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from . import layouts as LAY
from . import project as P
from .config import ffmpeg_bin

FRAME_T = 1.0            # lấy khung hình ở giây thứ 1 của cảnh (dấu khoanh hiện từ 0,3 s tới 2,2 s)
SHOW_T0, SHOW_T1 = 0.3, 2.2

PROMPT = """画像1はショート動画に使う動画の1コマです（スポーツの試合映像）。
薄い格子線と数字は位置の目安です（横: 左端0.0 → 右端1.0、縦: 上端0.0 → 下端1.0）。
この場面のナレーション:「{text}」
画面の中で「{target}」はどこにありますか。
- 見つかったら、その中心の位置 x, y（0〜1、小数2桁）と、それをちょうど囲む円の半径 r（画面の横幅に対する割合、0.03〜0.30）。
- 人物なら顔〜上半身の中心。ボールなど小さい物は物そのものの中心。
- 複数いる時は、ナレーションに一番合うもの（例: 主審 = 捕手の後ろに立つ黒い服の審判）。
- 画面に写っていない・はっきり分からない時は found を false に（推測で答えない）。
JSONのみ: {{"found": true, "x": 0.52, "y": 0.41, "r": 0.08, "why": "捕手の後ろで倒れている黒い服の人物"}}"""


def _display_frame(base: Path, it: dict, g: dict, out: Path) -> Path | None:
    """Khung hình đúng như sẽ hiện trong video (cùng cách cắt / phóng với render.video_part / prepare_image)."""
    src = base / it["file"]
    if not src.exists():
        return None
    w, h = g["w"], g["h"]
    if it.get("kind") == "video":
        crop = it.get("crop") or None
        pre = ""
        if crop:
            pre = (f"crop=trunc(iw*{float(crop.get('w', 1)):.4f}/2)*2:trunc(ih*{float(crop.get('h', 1)):.4f}/2)*2:"
                   f"trunc(iw*{float(crop.get('x', 0)):.4f}):trunc(ih*{float(crop.get('y', 0)):.4f}),")
        vf = f"{pre}scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        t = float(it.get("start", 0)) + FRAME_T
        subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                        "-vf", vf, str(out)], capture_output=True)
        return out if out.exists() else None
    from .render import prepare_image
    prepare_image(src, out, g, it.get("focus"))
    if not out.exists():
        return None
    Image.open(out).resize((w, h), Image.LANCZOS).save(out, "JPEG", quality=90)
    return out


def _with_grid(img: Path, out: Path) -> Path:
    im = Image.open(img).convert("RGB")
    W = 960
    im = im.resize((W, round(im.height * W / im.width)))
    dr = ImageDraw.Draw(im, "RGBA")
    for i in range(1, 10):
        x, y = W * i / 10, im.height * i / 10
        dr.line([(x, 0), (x, im.height)], fill=(255, 255, 255, 70), width=1)
        dr.line([(0, y), (W, y)], fill=(255, 255, 255, 70), width=1)
        dr.text((x + 2, 2), f"{i / 10:.1f}", fill=(255, 255, 0, 200))
        dr.text((2, y + 2), f"{i / 10:.1f}", fill=(255, 255, 0, 200))
    im.save(out, "JPEG", quality=88)
    return out


def locate_marks(pid: str, log, force: bool = False) -> int:
    """Tìm vị trí cần khoanh cho các cảnh có yêu cầu. Trả về số cảnh vừa tìm được."""
    from . import vision as VIS
    p = P.load(pid)
    if LAY.resolve(p) != "drama":
        return 0
    todo = [s for s in p["scenes"] if (s.get("mark") or "none") != "none" and (s.get("mark_target") or "").strip()
            and s.get("items")]
    todo = [s for s in todo if force or (s.get("mark_pos") or {}).get("key") != LAY._mark_key(s)]
    if not todo:
        return 0
    if VIS.provider() == "off":
        log("🎯 Đang tắt AI xem ảnh (Cài đặt) → không khoanh vùng tự động")
        return 0
    g = LAY.geometry("drama")
    base = P.pdir(pid)
    d = base / "media" / "_marks"
    d.mkdir(parents=True, exist_ok=True)
    log(f"🎯 Nhờ {VIS.provider_name()} tìm chỗ cần khoanh ở {len(todo)} cảnh...")
    found = 0
    for s in todo:
        it = s["items"][0]
        frame = _display_frame(base, it, g, d / f"{s['id']}.jpg")
        if not frame:
            log(f"  {s['id']}: không lấy được khung hình")
            continue
        grid = _with_grid(frame, d / f"{s['id']}_grid.jpg")
        try:
            data = VIS.ask_json(PROMPT.format(text=P.scene_plain_text(s), target=s["mark_target"]), [grid], d,
                                timeout=240)
        except Exception as e:  # noqa: BLE001
            log(f"  {s['id']}: AI xem ảnh lỗi ({str(e)[:100]}) → bỏ qua dấu khoanh cảnh này")
            continue

        def num(k, lo, hi, dv):
            try:
                return max(lo, min(hi, float(data.get(k, dv))))
            except (TypeError, ValueError):
                return dv
        pos = {"key": LAY._mark_key(s), "found": bool(data.get("found")), "x": num("x", 0.0, 1.0, 0.5),
               "y": num("y", 0.0, 1.0, 0.5), "r": num("r", 0.03, 0.3, 0.08), "t0": SHOW_T0, "t1": SHOW_T1,
               "why": str(data.get("why") or "")[:80]}
        P.update(pid, lambda pp, sid=s["id"], pos=pos: next(x for x in pp["scenes"] if x["id"] == sid)
                 .__setitem__("mark_pos", pos))
        if pos["found"]:
            found += 1
            log(f"  {s['id']}: {'⭕' if s['mark'] == 'circle' else '➘' if s['mark'] == 'arrow' else '❓'} "
                f"“{s['mark_target']}” ở ({pos['x']:.2f}, {pos['y']:.2f}) – {pos['why']}")
        else:
            log(f"  {s['id']}: không thấy “{s['mark_target']}” trong khung hình → không vẽ dấu ở cảnh này")
    return found


def job(pid: str, log) -> None:
    """Nút 🎯 AI khoanh lại: tìm lại vị trí cho mọi cảnh có yêu cầu khoanh."""
    n = locate_marks(pid, log, force=True)
    log(f"🎯 Xong: khoanh được {n} cảnh.", 1.0)
