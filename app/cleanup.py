"""🧹 Tự dọn video đã xuất xong, để đỡ tốn ổ đĩa.

- Xuất xong: xóa ngay file tạm trong render/ (hình không tiếng, âm thanh thô).
- Sau `clean_hours` giờ (mặc định 24) kể từ lần xuất / sửa cuối: xóa video nguồn tải về và ảnh ứng viên không dùng.
  Đoạn clip đang dùng được CẮT RIÊNG ra file nhỏ trước → vẫn xuất lại được, không phải tải lại.
- Luôn giữ: content, giọng đọc, ảnh / clip đang dùng, file bạn tự upload, ảnh AI tạo, video thành phẩm.
- Không đụng: video chưa xuất, video đang chạy; video đã xuất từ trước khi có tính năng này (trừ khi bật `clean_old`);
  video bạn CHƯA 👀 xem lại (chưa đánh dấu đã xem / đã đăng, hoặc ⚠️ bị xuất lại sau khi xem) → xem xong mới dọn.
"""
import re
import shutil
import subprocess
import time
import traceback
from pathlib import Path

from . import highlight as HL
from . import jobs, pause
from . import project as P
from .config import ffmpeg_bin, load_settings, save_settings, switch_sec

TEMP = ("video.mp4", "mix.wav", "narration.wav", "parts.txt")
UPLOAD = re.compile(r"(upload_[0-9a-f]{10}\.\w+|u[0-9a-f]{8}\.jpg)$")        # file bạn tự đưa vào (media.save_upload)
PAD = 4.0                 # cắt dư vài giây: đọc lại giọng dài hơn một chút vẫn đủ hình
_tried: dict[str, int] = {}


def _rm(f: Path) -> int:
    """Xóa 1 file, trả về số byte thật sự được trả lại (file dùng chung với bản ngôn ngữ khác thì chưa trả lại)."""
    try:
        st = f.stat()
        f.unlink()
        return st.st_size if st.st_nlink <= 1 else 0
    except OSError:           # Windows: file đang mở → để lần sau
        return 0


def temp_files(rdir: Path) -> int:
    return sum(_rm(f) for f in [rdir / n for n in TEMP] + list(rdir.glob("part_*.mp4")) + list(rdir.glob("img_*.jpg")) if f.exists())


def _key(c: dict) -> tuple:
    return c.get("file"), float(c.get("start") or 0) if c.get("kind") == "video" else 0


def _used(p: dict, s: dict) -> list[tuple[dict, float]]:
    """Clip mà bước xuất video sẽ dùng cho cảnh này + số giây cần giữ (cùng cách chọn với render.render)."""
    items = s.get("items") or []
    if not items or items[0].get("kind") != "video":
        return []
    D = float(s.get("duration") or 5) + 0.6
    clips = [items[0]]
    if s.get("picked") is False:
        clips += [c for c in s.get("candidates") or [] if c.get("kind") == "video" and _key(c) != _key(items[0])]
    k = max(1, min(len(clips), round(D / switch_sec(p))))
    return [(c, D / k + PAD) for c in clips[:k]]


def _cut(src: Path, start: float, dur: float, out: Path) -> bool:
    want = min(dur, HL.probe_duration(src) - start)
    if want < 0.5:
        return False
    tmp = out.with_suffix(".part.mp4")
    r = subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src), "-map", "0:v:0", "-an",
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-pix_fmt", "yuv420p", str(tmp)], capture_output=True)
    if r.returncode == 0 and tmp.exists() and HL.probe_duration(tmp) >= want - 0.5:
        tmp.replace(out)
        return True
    tmp.unlink(missing_ok=True)
    return False


def _refs(x, out: set) -> set:
    """Mọi đường dẫn media/… sources/… còn được nhắc tới trong project.json."""
    if isinstance(x, dict):
        for v in x.values():
            _refs(v, out)
    elif isinstance(x, list):
        for v in x:
            _refs(v, out)
    elif isinstance(x, str) and x.startswith(("media/", "sources/")):
        out.add(x)
    return out


def clean(pid: str, log) -> int:
    """Dọn 1 video đã xuất. Trả về số byte lấy lại được."""
    base = P.pdir(pid)
    p = P.load(pid)
    cuts: dict[tuple, dict] = {}
    for s in p.get("scenes") or []:
        for i, (c, dur) in enumerate(_used(p, s)):
            f = str(c.get("file") or "")
            if not f.startswith("sources/") or UPLOAD.search(f) or not (base / f).exists():
                continue
            rel = f"media/{s['id']}/clip_{i + 1}_{Path(f).stem[:12]}_{int(float(c.get('start') or 0) * 1000)}.mp4"
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            if _cut(base / f, float(c.get("start") or 0), dur, base / rel):
                cuts[(s["id"], *_key(c))] = {"file": rel, "start": 0.0}
            else:
                log(f"  ⚠️ {s['id']}: không cắt riêng được đoạn đang dùng → giữ nguyên video nguồn này")
    freed = 0

    def apply(pp):
        for s in pp.get("scenes") or []:
            keep = {_key(c) for c in s.get("items") or []} | {_key(c) for c, _ in _used(pp, s)}
            s["candidates"] = [c for c in s.get("candidates") or []
                               if _key(c) in keep or UPLOAD.search(str(c.get("file") or ""))
                               or str(c.get("src") or "").startswith(("ai-", "cover-"))]
            for lst in ("items", "candidates"):
                if s.get(lst):
                    s[lst] = [dict(c, **cuts.get((s["id"], *_key(c)), {})) for c in s[lst]]
        pp["cleaned"] = {"at": time.time()}

    with P._lock:                 # lưu project trước rồi mới xóa: tắt máy giữa chừng cũng không mất hình đang dùng
        keep = _refs(P.update(pid, apply), set())
        for sub in ("sources", "media"):
            for f in list((base / sub).rglob("*")):
                if f.is_file() and f.relative_to(base).as_posix() not in keep and not UPLOAD.search(f.name):
                    freed += _rm(f)
        freed += temp_files(base / "render")
        shutil.rmtree(base / ".thumbs", ignore_errors=True)
    log(f"🧹 Đã dọn video nguồn & ảnh thừa: lấy lại {freed / 1e6:.0f} MB", 1.0)
    return freed


def due() -> list[str]:
    """Video tới hạn dọn, cũ nhất trước."""
    st = load_settings()
    hours = float(st.get("clean_hours") or 0)
    if hours <= 0:
        return []
    now, since, out = time.time(), 0 if st.get("clean_old") else now_mark(), []
    for f in P.all_files():
        try:
            x = P.summary(f, "clean", lambda p: {"output": p.get("output") or "", "auto": (p.get("auto") or {}).get("state") or "",
                                                 "at": float((p.get("cleaned") or {}).get("at") or 0),
                                                 "seen": P.check_state(p) == "seen",
                                                 "seen_at": float((p.get("checked") or {}).get("at") or 0)})
            pid, edited = f.parent.name, f.stat().st_mtime
            if not x["output"] or x["auto"] in ("queued", "running", "waiting") or edited <= x["at"] + 10:
                continue
            if not x["seen"]:                    # 👀 chưa xem lại → giữ nguyên nguồn để bạn còn sửa ảnh / clip
                continue
            if abs(edited - x["seen_at"]) <= 5:  # thay đổi cuối chỉ là bấm 👀 → không tính lại giờ từ lúc bấm
                edited = 0
            done = (f.parent / x["output"]).stat().st_mtime          # mất file thành phẩm → lỗi → bỏ qua, không dọn
            if done >= since and now - max(done, edited) >= hours * 3600 and _tried.get(pid) != f.stat().st_mtime_ns \
                    and not jobs.running(pid):
                out.append((done, pid))
        except Exception:  # noqa: BLE001
            continue
    return [pid for _, pid in sorted(out)]


def now_mark() -> float:
    """Mốc bật tính năng: chỉ tự dọn video xuất từ lúc này trở đi."""
    t = float(load_settings().get("clean_from") or 0)
    if not t:
        t = time.time()
        save_settings({"clean_from": t})
    return t


def tick() -> None:
    """Hàng đợi gọi mỗi phút: dọn 1 video tới hạn."""
    now_mark()
    if pause.paused():
        return
    for pid in due()[:1]:
        _tried[pid] = (P.pdir(pid) / "project.json").stat().st_mtime_ns       # lỗi thì không thử lại mãi
        try:
            jobs.start(pid, "clean", clean)
        except RuntimeError:
            _tried.pop(pid, None)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
