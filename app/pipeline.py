"""🤖 Tự chạy hết các bước + hàng đợi thông minh + thư mục "chờ đăng" + gợi ý ý tưởng mỗi ngày.

Mỗi video bật tự chạy có trường "auto" trong project.json:
    {"mode": "review" | "full" | "voice" (chỉ content + giọng đọc) | "post" (content + giọng đọc + title/hashtag = bước 1, 2, 5), "state": "queued" | "running" | "waiting" | "done" | "error" | "stopped",
     "step": bước đang / vừa chạy, "did": [các bước đã chạy xong], "error": "...", "queued": giờ xếp hàng}
- review: viết content xong thì CHỜ bạn duyệt, duyệt xong tự làm tiếp tới hết.
- full:   tự duyệt luôn, chạy thẳng tới video + title/hashtag.

Hàng đợi: 1 luồng nền xem các video mỗi vài giây, chạy bước kế tiếp nếu còn chỗ:
- bước dùng Claude (viết content, title/hashtag): tối đa `auto_claude_slots` video cùng lúc (mặc định 2)
- tìm ảnh/video: tối đa `auto_media_slots` (mặc định 2)
- đọc giọng: tối đa `auto_tts_slots` (mặc định 1 = không đọc cùng lúc với xuất video, như trước giờ); xuất video: 1 video một lúc
Video nào xếp hàng trước chạy trước.
"""
import datetime as _dt
import json
import re
import shutil
import threading
import time
import traceback
from pathlib import Path

from . import jobs
from . import pause
from . import platforms as PF
from . import project as P
from .config import LIBRARY, load_settings

STEPS = ["script", "approve", "tts", "media", "render", "tiktok", "export"]
MODES = ("review", "full", "voice", "post")     # post: 1 Content + 2 Giọng đọc + 5 Đăng (title / hashtag), bỏ ảnh & xuất video
STEP_VI = {"script": "✍️ Viết content", "approve": "👀 Chờ bạn duyệt content", "tts": "🎙️ Đọc giọng",
           "media": "🖼️ Tìm ảnh & video", "render": "🎬 Xuất video", "tiktok": "#️⃣ Title & hashtag",
           "export": "📦 Chép vào thư mục chờ đăng", "fiximg": "🩺 Kiểm tra & sửa ảnh",
           "fresh": "🔄 Kiểm tra tin mới", "extend": "⏱️ Viết thêm cho đủ dài"}
SLOT = {"script": "claude", "tiktok": "claude", "fresh": "claude", "extend": "claude", "media": "media", "fiximg": "media", "tts": "tts", "render": "render"}
READY = LIBRARY / "ready"            # thư mục "chờ đăng" mặc định
PRESETS_FILE = LIBRARY / "presets.json"
DAILY_FILE = LIBRARY / "daily_ideas.json"

_lock = threading.RLock()
_started = False


# ------------------------------------------------------------------ các bước
def _media(pid, log):
    """Tìm ảnh & video. Đã có ảnh ở 1 số cảnh (VD chạy lại sau khi thiếu ảnh) → chỉ tìm các cảnh còn thiếu."""
    from .media import fill_all
    sc = P.load(pid).get("scenes") or []
    miss = [s["id"] for s in sc if P.needs_media(s)]
    fill_all(pid, log, only=miss if miss and len(miss) < len(sc) else None)


def _tts(pid, log):
    """Đọc giọng. Vừa ⏱️ viết thêm cho đủ dài → chỉ đọc cảnh mới / cảnh vừa sửa, giữ nguyên giọng đã đọc."""
    from .tts import synth
    p = P.load(pid)
    sc = p.get("scenes") or []
    todo = [s["id"] for s in sc if not s.get("audio") or s.get("audio_stale")]
    part = "extend" in ((p.get("auto") or {}).get("did") or []) and 0 < len(todo) < len(sc)
    synth(pid, log, only=todo if part else None)


def _fiximg(pid, log):
    """🩺 Sửa ảnh (từ Tổng quan): sửa / tìm lại ảnh; video đã xuất thì xuất lại (ảnh cắt theo mặt) và chép đè vào chờ đăng."""
    from .media import fix_images
    fix_images(pid, log)
    p = P.load(pid)
    if (p.get("auto") or {}).get("fix_render") and p.get("output"):
        def apply(pp):
            pp["exported_prev"] = pp.get("exported") or pp.get("exported_prev", "")
            pp["exported"] = ""
            pp["output"] = ""
        P.update(pid, apply)
        log("🎬 Video này đã xuất trước đó → xếp hàng xuất lại với ảnh đã sửa")


def start_fix(pid: str) -> dict:
    """Bật 🩺 sửa ảnh cho 1 video qua hàng đợi (cùng chỗ với tìm ảnh). Video đã xuất & chưa đăng → xuất lại sau khi sửa."""
    p = P.load(pid)
    if not p.get("scenes") or not p.get("script_approved"):
        raise ValueError("chưa có content đã duyệt")
    rerender = bool(p.get("output")) and not p.get("posted")

    def apply(pp):
        old = pp.get("auto") or {}
        pp["auto"] = {"mode": "full", "state": "queued", "step": "", "error": "", "queued": time.time(),
                      "did": [] if old.get("state") in (None, "done", "error", "stopped") else old.get("did", []),
                      "fix": True, "fix_render": rerender, "fix_only": not rerender}
    P.update(pid, apply)
    kick()
    return P.load(pid)


def start_rerender(pid: str) -> bool:
    """Đổi bố cục / nền cho video ĐÃ XUẤT (chưa đăng) → xuất lại qua hàng đợi, chép đè file cũ trong thư mục chờ đăng.
    Trả về True nếu đã xếp hàng xuất lại."""
    p = P.load(pid)
    if not p.get("output") or p.get("posted"):
        return False

    def apply(pp):
        pp["exported_prev"] = pp.get("exported") or pp.get("exported_prev", "")
        pp["exported"] = ""
        pp["output"] = ""
        pp["auto"] = {"mode": "full", "state": "queued", "step": "", "error": "", "queued": time.time(), "did": []}
    P.update(pid, apply)
    kick()
    return True


def missing_media(p: dict) -> list[str]:
    return [s["id"] for s in p.get("scenes") or [] if P.needs_media(s)]


def _fn(step):
    if step == "script":
        from .script_gen import generate
        return generate
    if step == "tts":
        return _tts
    if step == "extend":
        from .extend import run
        return run
    if step == "media":
        return _media
    if step == "fiximg":
        return _fiximg
    if step == "fresh":
        from .news_fresh import check
        return check
    if step == "render":
        from .render import render
        return render
    if step == "tiktok":
        from .script_gen import gen_tiktok
        return gen_tiktok
    raise ValueError(step)


def stage(p: dict) -> str:
    """Video đang ở bước nào (dùng cho cả video không bật tự chạy)."""
    sc = p.get("scenes") or []
    if not sc:
        return "script"
    if not p.get("script_approved"):
        return "approve"
    if not all(s.get("audio") and not s.get("audio_stale") for s in sc):
        return "tts"
    if any(P.needs_media(s) for s in sc):
        return "media"
    if not p.get("output"):
        return "render"
    if not (p.get("tiktok") or {}).get("captions"):
        return "tiktok"
    if not p.get("exported"):
        return "export"
    return "done"


def _next(p: dict) -> str:
    """Bước kế tiếp của video tự chạy. Bước đã chạy xong 1 lần (did) thì không chạy lại
    (VD tìm ảnh xong mà còn 1 cảnh trống → vẫn đi tiếp, bước xuất video tự báo nếu thiếu)."""
    did = set((p.get("auto") or {}).get("did") or [])
    sc = p.get("scenes") or []
    if not sc:
        return "script"
    if not p.get("script_approved"):
        return "approve"
    a = p.get("auto") or {}
    if a.get("fix") and "fiximg" not in did:
        return "fiximg"
    if a.get("fix_only") and "fiximg" in did:
        return "done"           # video chưa xuất: chỉ sửa ảnh, không tự chạy tiếp
    if "fresh" not in did and stage_needs(p, "tts"):
        from .news_fresh import needs_check
        if needs_check(p):
            return "fresh"      # 📰 tin tức: tra lại tin mới nhất trước khi đọc giọng
    # ⏱️ đọc ở 1x dưới 55s → tự viết thêm 1 lần, vẫn thiếu mới bỏ. Video cũ đã đủ ảnh (đang xuất lại / sửa ảnh) thì không xét.
    if not stage_needs(p, "tts") and ("tts" in did or stage_needs(p, "media")) and too_short(p):
        return "extend" if "extend" not in did and load_settings().get("tts_extend", True) else "short"
    steps = {"voice": ("tts",), "post": ("tts", "tiktok")}.get(a.get("mode"), ("tts", "media", "render", "tiktok", "export"))
    for st in steps:
        if st not in did and stage_needs(p, st):
            return st
    return "done"


def stage_needs(p: dict, st: str) -> bool:
    sc = p.get("scenes") or []
    if st == "tts":
        return not all(s.get("audio") and not s.get("audio_stale") for s in sc)
    if st == "media":
        return any(P.needs_media(s) for s in sc)
    if st == "render":
        return not p.get("output")
    if st == "tiktok":
        return not (p.get("tiktok") or {}).get("captions")
    if st == "export":
        return not p.get("exported")
    return False


def set_auto(pid: str, mode: str | None) -> dict:
    """Bật (review / full / voice) hoặc tắt (None) tự chạy cho 1 video."""
    def apply(p):
        if mode in MODES:
            old = p.get("auto") or {}
            p["auto"] = {"mode": mode, "state": "queued", "step": "", "error": "",
                         "did": [] if old.get("state") in (None, "done", "error", "stopped") else old.get("did", []),
                         "queued": time.time()}
        elif p.get("auto"):
            p["auto"]["state"] = "stopped"
    p = P.update(pid, apply)
    kick()
    return p


_daily_stop = threading.Event()


def stop_all() -> dict:
    """⏹ Dừng hẳn tất cả: bỏ mọi video khỏi hàng đợi tự chạy, tắt luôn các việc đang chạy
    (cả việc đang đứng yên vì ⏸ tạm dừng), autopilot tin tức không tạo thêm video trong lượt đang chạy."""
    from . import news_auto
    news_auto._stop.set()
    _daily_stop.set()
    jobs.cancel_bg("__news_auto__")      # tắt Claude đang đọc báo / viết ý tưởng
    jobs.cancel_bg("__daily__")
    from . import hot_news
    hot_news._stop.set()
    jobs.cancel_bg("__hot_news__")
    n_auto = 0
    with _lock:
        for f in P.all_files():
            try:
                if P.summary(f, "auto", lambda p: (p.get("auto") or {}).get("state")) not in ("queued", "running", "waiting"):
                    continue
                p = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if (p.get("auto") or {}).get("state") in ("queued", "running", "waiting"):
                try:
                    P.update(p["id"], lambda pp: pp["auto"].__setitem__("state", "stopped"))
                    n_auto += 1
                except Exception:  # noqa: BLE001
                    pass
    ids = jobs.running_ids()
    for pid in ids:
        jobs.cancel(pid)
    stopped = sum(jobs.wait(pid, 8) for pid in ids)
    if pause.paused():
        pause.resume()          # mọi việc đã dừng hẳn → bỏ trạng thái tạm dừng (hàng đợi đã trống)
    return {"queue": n_auto, "jobs": len(ids), "still": len(ids) - stopped}


def remove(pid: str, wait: float = 8) -> str:
    """🗑️ Xóa 1 video, kể cả khi đang chạy: dừng hẳn việc đang làm rồi chuyển vào thùng rác.
    Trả về "now" (đã xóa) hoặc "later" (việc đang chạy chưa dừng kịp → tự xóa ngay khi nó dừng)."""
    from . import trash
    try:
        if (P.load(pid).get("auto") or {}).get("state") in ("queued", "running", "waiting"):
            set_auto(pid, None)
    except Exception:  # noqa: BLE001
        pass
    if jobs.running(pid):
        jobs.cancel(pid)
        jobs.wait(pid, wait)
    if jobs.running(pid):
        def later():
            if (P.PROJECTS / pid).exists():
                trash.move(pid)
        jobs.cancel(pid, then=later)
        return "later"
    trash.move(pid)
    return "now"


def too_short(p: dict) -> str:
    """⏱️ Luật phụ: giọng đọc quy về tốc độ 1x mà tổng dưới `tts_min_sec` giây (mặc định 55) → bỏ, không làm tiếp video này.
    📘 Facebook dùng mức riêng `fb_min_sec` (video thật phải trên 20 giây).
    Chỉ áp cho video đặt thời lượng ≥ mức đó (video 30–45 giây vốn ngắn thì không tính). Trả lời nhắn lỗi, hoặc "" nếu ổn."""
    lim, fb = PF.min_sec(p), PF.is_fb(p)
    if lim <= 0 or float(p.get("duration") or 0) < lim:
        return ""
    at1x = PF.voice_sec(p)
    if not at1x or at1x >= lim:
        return ""
    tried = "đã tự viết thêm 1 lần nhưng " if "extend" in ((p.get("auto") or {}).get("did") or []) else ""
    return (f"⏹ Bỏ video: {tried}giọng đọc {'' if fb else 'ở tốc độ 1x '}chỉ được {at1x:.1f}s (dưới {lim:g}s) – content quá ngắn nên không làm tiếp. "
            "Muốn làm tiếp: sửa content rồi đọc lại giọng, hoặc bấm ↻ Chạy lại cái lỗi để tool viết thêm lần nữa.")


def _mark(pid: str, **kw):
    def apply(p):
        a = p.setdefault("auto", {})
        a.update(kw)
        a["updated"] = time.time()
    return P.update(pid, apply)


def _running_slots() -> dict:
    used = {"claude": 0, "media": 0, "tts": 0, "render": 0}
    with jobs._lock:
        for j in jobs._jobs.values():
            if j["status"] == "running":
                k = SLOT.get(j["name"])
                if k:
                    used[k] += 1
    return used


def _limits() -> dict:
    from . import tts
    s = load_settings()
    return {"claude": max(1, int(s.get("auto_claude_slots") or 2)),
            "media": max(1, int(s.get("auto_media_slots") or 2)), "tts": tts.slots(), "render": 1}


def _full(k: str, used: dict, lim: dict) -> bool:
    if used[k] >= lim[k]:
        return True
    # đọc giọng để 1 → card đồ họa chỉ làm 1 việc một lúc (đọc giọng hoặc xuất video)
    return k in ("tts", "render") and lim["tts"] == 1 and used["tts"] + used["render"] >= 1


def tick() -> None:
    """1 vòng hàng đợi: cập nhật trạng thái các video tự chạy, chạy bước kế tiếp nếu còn chỗ."""
    if pause.paused():
        return              # ⏸ tạm dừng khẩn cấp: không bắt đầu việc mới
    with _lock:
        autos = []
        for f in P.all_files():
            try:
                # chỉ xem trạng thái tự chạy (có bộ nhớ đệm), video đang tự chạy mới đọc cả file
                if P.summary(f, "auto", lambda p: (p.get("auto") or {}).get("state")) not in ("queued", "running", "waiting"):
                    continue
                p = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            a = p.get("auto") or {}
            if a.get("state") in ("queued", "running", "waiting"):
                autos.append(p)
        autos.sort(key=lambda p: (p["auto"].get("queued") or 0, p["id"]))
        used, lim = _running_slots(), _limits()
        for p in autos:
            pid, a = p["id"], p["auto"]
            if jobs.running(pid):
                continue
            if a.get("state") == "running" and a.get("step"):
                j = jobs.get(pid)
                mine = j.get("name") == a["step"] and (j.get("started") or 0) >= (a.get("started") or 0) - 1
                if mine and j.get("status") == "error":
                    if pause.paused_during(j.get("started") or 0) and (a.get("pause_retry") or 0) < 2:
                        # lỗi xảy ra quanh lúc ⏸ tạm dừng (VD Claude quá giờ chờ vì bị đóng băng) → chạy lại bước đó
                        _mark(pid, state="queued", error="", pause_retry=(a.get("pause_retry") or 0) + 1)
                        continue
                    _mark(pid, state="error", error=j.get("error") or "lỗi không rõ")
                    continue
                if mine and j.get("status") == "done":
                    p = P.update(pid, lambda pp: pp["auto"].setdefault("did", []).append(pp["auto"]["step"]))
                    a = p["auto"]
                    miss = missing_media(p) if a.get("step") in ("media", "fiximg") else []
                    if miss:     # không xuất video có cảnh trống
                        _mark(pid, state="error", error=f"🖼️ Thiếu ảnh ở {len(miss)} cảnh ({', '.join(miss[:8])}). Thêm ảnh tay ở bước "
                                                        "Ảnh & video, hoặc bấm ↻ Chạy lại cái lỗi – tool chỉ tìm lại các cảnh thiếu.")
                        continue
            nxt = _next(p)
            if nxt == "approve":
                if a.get("mode") in ("full", "voice", "post"):
                    p = P.update(pid, lambda pp: pp.__setitem__("script_approved", True))
                    nxt = _next(p)
                else:
                    if a.get("state") != "waiting":
                        _mark(pid, state="waiting", step="approve")
                    continue
            if nxt == "short":
                _mark(pid, state="error", step="tts", error=too_short(p))
                continue
            if nxt == "done":
                _mark(pid, state="done", step="")
                continue
            if nxt == "export":
                try:
                    export(pid)
                    p = P.update(pid, lambda pp: pp["auto"].setdefault("did", []).append("export"))
                    _mark(pid, state="done", step="")
                except Exception as e:  # noqa: BLE001
                    _mark(pid, state="error", step="export", error=str(e))
                continue
            k = SLOT[nxt]
            if _full(k, used, lim):
                if a.get("state") != "queued" or a.get("step") != nxt:
                    _mark(pid, state="queued", step=nxt)
                continue
            try:
                t0 = time.time()
                jobs.start(pid, nxt, _fn(nxt))
                used[k] += 1
                _mark(pid, state="running", step=nxt, error="", started=t0)
            except RuntimeError:
                pass        # tab khác vừa bắt đầu 1 việc khác của video này → vòng sau thử lại


def kick() -> None:
    try:
        tick()
    except Exception:  # noqa: BLE001
        traceback.print_exc()


def _loop():
    last_daily = 0.0
    while True:
        kick()
        if time.time() - last_daily > 60:
            last_daily = time.time()
            try:
                from . import cleanup
                cleanup.tick()                 # 🧹 dọn video đã xuất quá 24 giờ
                if not pause.paused():
                    # 🌅 Ý tưởng mỗi ngày đã bỏ khỏi giao diện → không tự chạy ngầm nữa (daily_check vẫn giữ để dùng lại sau)
                    from . import news_auto
                    news_auto.check()          # 📰 tự làm video từ báo mỗi sáng
                    from . import hot_news
                    hot_news.check()           # ⚡ tin nóng giữa ngày
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        time.sleep(3)


def start() -> None:
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_loop, daemon=True, name="autopilot").start()


# ------------------------------------------------------------------ thư mục chờ đăng
def ready_dir():
    from pathlib import Path
    s = load_settings().get("ready_dir") or ""
    d = Path(s) if s.strip() else READY
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", name).strip(" .")
    return name[:70] or "video"


def export(pid: str) -> dict:
    """Chép video đã xuất vào thư mục chờ đăng + file .txt có sẵn title, 5 hashtag, bình luận ghim, chữ ảnh bìa."""
    p = P.load(pid)
    if not p.get("output"):
        raise RuntimeError("Video chưa được xuất")
    src = (P.pdir(pid) / p["output"])
    if not src.exists():
        raise RuntimeError("Không thấy file video đã xuất")
    from .languages import LANGS
    lang = p.get("lang") or "ja"
    flag = lang.upper()          # JA / KO … (tên file không dùng emoji cho chắc)
    fb = PF.is_fb(p)
    base = f"{time.strftime('%m%d')}_{'FB_' if fb else ''}{flag}_{_safe(p.get('title') or pid)}"
    d = ready_dir()
    if fb:                       # 📘 video Facebook để riêng 1 thư mục con, khỏi đăng nhầm kênh
        d = d / "facebook"
        d.mkdir(exist_ok=True)
    dst = d / f"{base}.mp4"
    prev = p.get("exported_prev") or ""
    if prev and Path(prev).parent == d:
        dst = Path(prev)      # xuất lại sau khi sửa ảnh → chép đè đúng file cũ (không sinh thêm bản trùng)
    k = 2
    while dst.exists() and p.get("exported") != str(dst) and str(dst) != prev:
        dst = d / f"{base} ({k}).mp4"
        k += 1
    shutil.copy2(src, dst)
    tk = p.get("tiktok") or {}
    tags = " ".join(t["tag"] for t in (tk.get("hashtags") or []) if t.get("on", True))
    lines = [f"🎬 {p.get('title', '')}", "", "【Title】", tk.get("caption") or "", "", "【Hashtag】", tags]
    if tk.get("captions"):
        lines += ["", "【Các title khác】"] + [f"- {c.get('ja', '')}" for c in tk["captions"][1:]]
    if tk.get("pinned"):
        lines += ["", "【Bình luận ghim】"] + [f"- {c.get('text', '')}" for c in tk["pinned"]]
    if tk.get("covers"):
        lines += ["", "【Chữ ảnh bìa】"] + [f"- {c.get('text', '')}" for c in tk["covers"]]
    if any(str(it.get("src") or "").startswith(("ai-", "cover-antigravity", "cover-gemini"))
           for s in p.get("scenes") or [] for it in s.get("items") or []):
        lines += ["", "⚠️ Video có hình do AI tạo / sửa → khi đăng " + ("Facebook" if fb else "TikTok") + " bật nhãn «Nội dung do AI tạo»."]
    dst.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    P.update(pid, lambda pp: (pp.__setitem__("exported", str(dst)), pp.pop("exported_prev", None)))
    return {"ok": True, "path": str(dst)}


# ------------------------------------------------------------------ mẫu cài đặt theo kênh
PRESET_KEYS = ("lang", "genre", "sport", "audience", "duration", "video_pct", "voice", "bgm", "layout", "bg", "screen", "writer", "platform")


def presets() -> list[dict]:
    try:
        return json.loads(PRESETS_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []


def save_preset(name: str, data: dict) -> list[dict]:
    name = (name or "").strip()[:60]
    if not name:
        raise ValueError("Đặt tên cho mẫu nhé")
    item = {"name": name, **{k: data[k] for k in PRESET_KEYS if data.get(k) not in (None, "")}}
    lst = [x for x in presets() if x.get("name") != name] + [item]
    PRESETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PRESETS_FILE.write_text(json.dumps(lst, ensure_ascii=False, indent=2), encoding="utf-8")
    return lst


def delete_preset(name: str) -> list[dict]:
    lst = [x for x in presets() if x.get("name") != name]
    PRESETS_FILE.write_text(json.dumps(lst, ensure_ascii=False, indent=2), encoding="utf-8")
    return lst


# ------------------------------------------------------------------ gợi ý ý tưởng mỗi ngày
_daily_running = threading.Lock()


def daily_state() -> dict:
    try:
        return json.loads(DAILY_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"date": "", "groups": [], "status": ""}


def _save_daily(d: dict) -> None:
    DAILY_FILE.parent.mkdir(parents=True, exist_ok=True)
    DAILY_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def daily_check(now=None) -> bool:
    """Đến giờ (mặc định 07:00) mà hôm nay chưa chạy → chạy gợi ý cho các ngách đã lưu.
    Mở tool muộn hơn giờ đó thì chạy ngay khi mở."""
    s = load_settings()
    niches = s.get("daily_niches") or []
    if not s.get("daily_ideas") or not niches:
        return False
    now = now or _dt.datetime.now()
    hh, mm = (str(s.get("daily_time") or "07:00").split(":") + ["0"])[:2]
    try:
        due = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    except ValueError:
        due = now.replace(hour=7, minute=0, second=0, microsecond=0)
    st = daily_state()
    if now < due or st.get("date") == now.date().isoformat() or _daily_running.locked():
        return False
    threading.Thread(target=run_daily, args=(niches,), daemon=True).start()
    return True


def run_daily(niches: list[dict]) -> dict:
    if not _daily_running.acquire(blocking=False):
        return daily_state()
    try:
        from .extras import suggest_ideas
        today = _dt.date.today().isoformat()
        d = {"date": today, "groups": [], "status": "running", "started": time.time()}
        _save_daily(d)
        jobs.bind("__daily__")
        _daily_stop.clear()
        for n in niches:
            if _daily_stop.is_set():
                break
            g = {"label": n.get("label") or n.get("niche", "")[:40], "niche": n.get("niche", ""),
                 "lang": n.get("lang") or "ja", "story": n.get("story") or "any", "ideas": [], "error": "",
                 "sport": n.get("sport") or ""}
            try:
                g["ideas"] = suggest_ideas(g["lang"], g["niche"], n.get("genre") or "any", int(n.get("count") or 10),
                                           n.get("audience") or "all", g["story"])
                if g["sport"]:          # ngách lưu từ nút môn → mọi ý tưởng thuộc môn đó
                    for x in g["ideas"]:
                        x["sport"] = g["sport"]
            except Exception as e:  # noqa: BLE001
                g["error"] = str(e)
            d["groups"].append(g)
            _save_daily(d)
        if load_settings().get("daily_calendar") and not _daily_stop.is_set():
            # 📅 kèm ý tưởng theo dịp sắp tới + 🎂 ngày này năm xưa cho từng (nước, lĩnh vực) đã lưu (tối đa 3)
            from .extras import calendar_ideas
            pairs = list(dict.fromkeys((n.get("lang") or "ja", n.get("sport")) for n in niches if n.get("sport")))[:3]
            for lang, sp in pairs:
                if _daily_stop.is_set():
                    break
                g = {"label": "📅 Dịp sắp tới & ngày này năm xưa", "niche": "", "lang": lang, "story": "any", "ideas": [],
                     "error": "", "sport": sp}
                try:
                    g["ideas"] = calendar_ideas(lang, sp, None, 6)["ideas"]
                except Exception as e:  # noqa: BLE001
                    g["error"] = str(e)
                d["groups"].append(g)
                _save_daily(d)
        d["status"] = "stopped" if _daily_stop.is_set() else "done"
        d["finished"] = time.time()
        _save_daily(d)
        return d
    except jobs.Cancelled:
        d["status"] = "stopped"
        _save_daily(d)
        return d
    finally:
        jobs.unbind()
        _daily_running.release()
