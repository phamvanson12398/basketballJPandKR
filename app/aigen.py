"""🤖 Ảnh / video minh họa do AI tạo (Antigravity, dự phòng Gemini cho ảnh) – chỉ dùng KHI CẦN:
  • tự động: cảnh tìm hết các nguồn vẫn không có ảnh / video thật (tối đa vài cảnh mỗi video, không làm với tin tức);
  • bạn bấm 🤖 Ảnh AI / 🎬 Video AI ở cảnh đó.
Antigravity có sẵn công cụ tạo ẢNH (generate_image) nhưng KHÔNG có công cụ tạo video (tài liệu chính thức, 12/2026); video chỉ
được khi bạn cài thêm plugin tạo video cho Antigravity → mặc định tự động chỉ tạo ảnh.
Không vẽ mặt người thật; trên video có nhãn nhỏ “※AI生成イメージ” (xem layouts.cover_overlay)."""
import secrets
import shutil
import threading
import time
from pathlib import Path

from PIL import Image, ImageStat

from . import jobs
from . import project as P
from .config import load_settings

MODES = ("both", "image", "off")
MAX_IMAGE, MAX_VIDEO = 4, 2             # tối đa tự tạo mỗi video (video AI tốn nhiều lượt hơn)
IMG_EXT, VID_EXT = (".png", ".jpg", ".jpeg", ".webp"), (".mp4", ".webm", ".mov")
LABEL = {"ja": "※AI生成イメージ", "ko": "※AI 생성 이미지", "en": "AI-generated image", "en_gb": "AI-generated image",
         "fr": "Image générée par IA", "de": "KI-generiertes Bild"}
_lock = threading.Lock()                # mỗi lúc 1 lượt (nhiều video cùng chạy → không dồn vào Antigravity)
_no_video_until = 0.0                   # Antigravity báo không có công cụ tạo video → tạm thôi, dùng ảnh


class NoTool(RuntimeError):
    """Không dùng được công cụ này (chưa cài / không hỗ trợ) → thử cảnh khác cũng vô ích."""


def mode() -> str:
    v = load_settings().get("ai_media") or "image"
    return v if v in MODES else "image"


def is_ai(it: dict) -> bool:
    return str((it or {}).get("src") or "").startswith("ai-")


def visual(p: dict, scene: dict, kind: str, note: str = "") -> str:
    """Mô tả cảnh cần tạo + luật an toàn."""
    from .languages import get
    what = ("ONE photorealistic landscape 16:9 image" if kind == "image" else
            "ONE photorealistic landscape 16:9 video clip, about 8 seconds, no speech, one simple continuous camera shot")
    return (f"Create {what} illustrating one scene of a short documentary video for viewers in {get(p.get('lang'))['country']}.\n"
            f"Video title: {p.get('title', '')}\nScene narration: {P.scene_plain_text(scene).strip()}\n"
            f"Search words for this scene: {scene.get('video_query' if kind == 'video' else 'image_query') or ''}\n"
            + (f"The user's own description (follow it within the rules below): {note.strip()[:600]}\n" if note.strip() else "") +
            "Rules:\n"
            "- Show the place, objects, atmosphere or action that the narration talks about, matching its country and era.\n"
            "- NEVER depict a real, identifiable person. If a person is needed, use an anonymous figure: from behind, in silhouette, "
            "far away, or only hands. No recognizable face, no real player name or number on clothing.\n"
            "- Do not make it look like news footage or evidence of a real event. No text, letters, logos, flags or watermark.\n"
            "- No gore, no sexual content.\n"
            "- Realistic light and colors, one clear subject in the center, sharp, not cartoon, not CGI look.")


def tool_note(token: str) -> str:
    """Dặn agy cách lưu ảnh: chạy ngầm không ai bấm cho phép chép file → ảnh để ở chỗ công cụ lưu cũng được, tool tự tìm theo mã."""
    return (f"- 画像は generate_image ツールで作り、ImageName は必ず {token} にする。\n"
            "- このフォルダへのコピーに許可が必要な時はコピーしなくてよい（ツールが保存した場所のままでよい）。\n")


def _found(work: Path, token: str, t0: float, exts: tuple) -> Path | None:
    """File agy vừa tạo: trong thư mục làm việc, hoặc agy để lại trong thư mục riêng của nó (chỉ nhận đúng mã của lượt này)."""
    got = [f for f in work.rglob("*") if f.suffix.lower() in exts and f.is_file()]
    if not got:
        home = Path.home() / ".gemini"
        try:
            got = [f for f in home.rglob(f"*{token}*") if f.suffix.lower() in exts and f.is_file() and f.stat().st_mtime >= t0 - 5]
        except OSError:
            got = []
    return max(got, key=lambda f: f.stat().st_mtime) if got else None


def _agy(prompt: str, kind: str, work: Path) -> Path:
    from .claude_cli import run_agy
    token = f"scene_{secrets.token_hex(4)}"
    name = token + (".png" if kind == "image" else ".mp4")
    t0 = time.time()
    ans = run_agy(f"{'画像' if kind == 'image' else '動画'}を1つ生成する作業です。あなたの{'画像生成' if kind == 'image' else '動画生成'}ツールを使い、"
                  f"次の指示どおりに作って、このフォルダに {name} という名前で保存してください。\n"
                  + (tool_note(token) if kind == "image" else "") +
                  "- プログラムで図形を描く、ネットから拾う、静止画をつないで動画にする、といった代用は禁止。\n"
                  "- 生成ツールが使えない時は何も作らず {\"ok\": false, \"no_tool\": true} だけを出力する。\n\n"
                  + prompt + "\n\n保存できたら {\"ok\": true} だけを出力すること。", work, timeout=300 if kind == "image" else 900)
    f = _found(work, token, t0, IMG_EXT if kind == "image" else VID_EXT)
    if f:
        return f
    if '"no_tool":true' in (ans or "").replace(" ", "").lower():
        raise NoTool(f"Antigravity của bạn chưa có công cụ tạo {'ảnh' if kind == 'image' else 'video (cần cài thêm plugin tạo video)'}")
    raise RuntimeError(f"Antigravity không tạo được ({(ans or 'không trả lời').strip()[:120]})")


def _gemini(prompt: str, work: Path) -> Path:
    from .cover import gemini_image
    f = work / "gemini.jpg"
    if not gemini_image([{"text": prompt}], f, lambda m: None):
        raise RuntimeError("Gemini không tạo được ảnh")
    return f


def _make(p: dict, scene: dict, kind: str, note: str, log) -> dict:
    """Tạo 1 ảnh / video cho cảnh → item."""
    from . import highlight as HL
    prompt = visual(p, scene, kind, note)
    base = P.pdir(p["id"])
    d = base / "media" / scene["id"]
    d.mkdir(parents=True, exist_ok=True)
    work = d / f"_ai_{secrets.token_hex(3)}"
    work.mkdir()
    tok = secrets.token_hex(3)
    try:
        jobs.acquire(_lock)
        try:
            used = "antigravity"
            try:
                f = _agy(prompt, kind, work)
            except Exception as e:  # noqa: BLE001
                if kind != "image" or not (load_settings().get("gemini_api_key") or "").strip():
                    raise
                log(f"    🤖 {str(e)[:120]} → thử Gemini")
                f, used = _gemini(prompt, work), "gemini"
        finally:
            _lock.release()
        if kind == "image":
            im = Image.open(f).convert("RGB")
            if min(im.size) < 360 or max(ImageStat.Stat(im.convert("L")).stddev) < 4:
                raise RuntimeError("ảnh AI tạo ra quá nhỏ hoặc trống")
            im.save(d / f"ai_{tok}.jpg", "JPEG", quality=93)
            return {"kind": "image", "file": f"media/{scene['id']}/ai_{tok}.jpg", "url": "", "page": "", "src": f"ai-{used}"}
        dur = HL.probe_duration(f)
        if dur < 2:
            raise RuntimeError("video AI tạo ra bị hỏng hoặc quá ngắn")
        dst = base / "sources" / f"ai_{tok}{f.suffix.lower()}"
        dst.parent.mkdir(exist_ok=True)
        shutil.copyfile(f, dst)
        HL.frame_at(dst, dur / 2, d / f"ai_{tok}.jpg", 480)
        return {"kind": "video", "file": f"sources/{dst.name}", "start": 0.0, "url": "", "thumb": f"media/{scene['id']}/ai_{tok}.jpg",
                "score": 0, "src": f"ai-{used}"}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def make(p: dict, scene: dict, kind: str, log, note: str = "") -> dict:
    """Video không tạo được → ảnh."""
    global _no_video_until
    if kind == "video" and time.time() < _no_video_until:
        log("    🎬 Antigravity vừa báo chưa tạo được video → dùng ảnh AI")
        kind = "image"
    if kind == "video":
        log(f"  🎬 {scene['id']}: nhờ Antigravity tạo video minh họa (có thể mất vài phút)...")
        try:
            return _make(p, scene, "video", note, log)
        except Exception as e:  # noqa: BLE001
            if isinstance(e, NoTool):
                _no_video_until = time.time() + 3 * 3600
            log(f"    🎬 {str(e)[:160]} → tạo ảnh AI thay thế")
    log(f"  🤖 {scene['id']}: nhờ AI tạo ảnh minh họa (khoảng 1–3 phút)...")
    return _make(p, scene, "image", note, log)


def _put(pid: str, sid: str, item: dict, manual: bool) -> None:
    def apply(pp):
        for s in pp["scenes"]:
            if s["id"] == sid and (manual or not s.get("items")):
                s["items"] = [item]
                same = [c for c in s.get("candidates") or [] if c.get("kind") == item["kind"]]
                s["candidates"] = [item] + same
                s["picked"] = manual
                s.pop("media_error", None)
                if manual:
                    s["kind"], s["locked_kind"] = item["kind"], True
    P.update(pid, apply)


def run_scene(pid: str, log, sid: str, kind: str = "image", note: str = "") -> None:
    """Bạn bấm nút ở 1 cảnh."""
    p = P.load(pid)
    s = next(x for x in p["scenes"] if x["id"] == sid)
    it = make(p, s, "video" if kind == "video" else "image", log, note)
    _put(pid, sid, it, manual=True)
    log(f"✅ Đã tạo {'video' if it['kind'] == 'video' else 'ảnh'} AI cho {sid}. Khi đăng TikTok nhớ bật nhãn nội dung AI.", 1.0)


def fill_missing(pid: str, sids: list[str], log) -> list[str]:
    """Cảnh tìm hết nguồn vẫn trống → AI tạo hình minh họa. Trả về các cảnh vẫn còn trống."""
    p, m = P.load(pid), mode()
    todo = [s for s in p.get("scenes") or [] if s["id"] in sids and not s.get("items")]
    if not todo or m == "off":
        return [s["id"] for s in todo]
    if p.get("genre") == "news":
        log("🤖 Video tin tức: không tự dùng hình AI (dễ bị hiểu là hình thật của sự việc).")
        return [s["id"] for s in todo]
    have = [it for s in p["scenes"] for it in s.get("items") or [] if is_ai(it)]
    n_vid = sum(it["kind"] == "video" for it in have)
    n_img = len(have) - n_vid
    log(f"🤖 Còn {len(todo)} cảnh không có ảnh / video thật → nhờ AI tạo hình minh họa", 0.94)
    fails, left = 0, []
    for s in todo:
        kind = "video" if s.get("kind") == "video" and m == "both" and n_vid < MAX_VIDEO else "image"
        if fails >= 2 or (kind == "image" and n_img >= MAX_IMAGE):
            left.append(s["id"])
            continue
        try:
            it = make(p, s, kind, log)
        except Exception as e:  # noqa: BLE001
            log(f"    🤖 {str(e)[:180]}")
            fails += 1
            left.append(s["id"])
            continue
        _put(pid, s["id"], it, manual=False)
        n_vid, n_img = n_vid + (it["kind"] == "video"), n_img + (it["kind"] == "image")
    done = len(todo) - len(left)
    if done:
        log(f"  🤖 Đã tạo hình AI cho {done} cảnh (có nhãn nhỏ trên video). Khi đăng TikTok nhớ bật nhãn nội dung AI.")
    return left
