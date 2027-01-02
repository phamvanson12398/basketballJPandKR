"""Lưu / đọc dự án (mỗi video là một thư mục trong projects/)."""
import json
import re
import threading
import time
import uuid
from pathlib import Path

from . import languages as LG
from . import platforms as PF
from .config import PROJECTS, VIDEO_RATIO

_lock = threading.RLock()


def new_id(title: str) -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{uuid.uuid4().hex[:4]}"


def pdir(pid: str) -> Path:
    if not re.fullmatch(r"[\w\-]+", pid):
        raise ValueError("id không hợp lệ")
    return PROJECTS / pid


def _default_bgm_volume() -> float:
    from .config import load_settings
    try:
        return min(0.6, max(0.0, float(load_settings().get("default_bgm_volume", 0.15))))
    except (TypeError, ValueError):
        return 0.15


def create(title: str, topic: str, duration: int, genre: str = "sports", video_pct: int = 30,
           news: dict | None = None, lang: str = "ja", ranking_n: int | None = None,
           sport: str = "other", audience: str = "all", platform: str = "tiktok") -> dict:
    pid = new_id(title)
    d = pdir(pid)
    for sub in ("audio", "media", "sources", "render"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    p = {
        "id": pid,
        "title": title.strip(),
        "topic": topic.strip(),
        "duration": int(duration),
        "platform": PF.norm(platform),     # đăng ở đâu: tiktok / facebook (Reels ngắn)
        "genre": genre if genre in ("sports", "biography", "general", "news", "ranking", "brand", "history") else "sports",
        "ranking_n": max(3, min(10, int(ranking_n))) if genre == "ranking" and ranking_n else None,
        "sport": sport or "other",   # môn thể thao: baseball / basketball / sumo / soccer / other
        "audience": audience if audience in ("all", "35plus") else "all",   # khán giả: mọi lứa tuổi / 35+ (hoài niệm)
        "news": news or {},       # tin tức: {region, days, category}
        "lang": lang if lang in LG.LANGS else LG.DEFAULT,   # ngôn ngữ video
        "video_pct": max(0, min(100, int(video_pct))),
        "created": time.time(),
        "script_approved": False,
        "scenes": [],
        "voice": {"mode": "clone", "voice": "", "instruct": "", "speed": 0.94 if audience == "35plus" else 1.0},
        "bgm": {"file": "__auto__", "volume": _default_bgm_volume()},   # nhạc nền tự chọn theo thể loại · âm lượng theo Cài đặt
        "output": "",
    }
    save(p)
    return p


def load(pid: str) -> dict:
    with _lock:
        return json.loads((pdir(pid) / "project.json").read_text(encoding="utf-8"))


def save(p: dict) -> None:
    with _lock:
        f = pdir(p["id"]) / "project.json"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(f)


def update(pid: str, fn) -> dict:
    """Đọc – sửa – ghi an toàn giữa các luồng."""
    with _lock:
        p = load(pid)
        fn(p)
        save(p)
        return p


_summ: dict = {}      # (đường dẫn, loại) → (mtime, size, giá trị)


def summary(f: Path, kind: str, fn):
    """Tóm tắt 1 project.json, chỉ đọc lại file khi file đã đổi (mỗi video ~300 KB: đọc hết vài trăm video
    mỗi 3 giây làm tool ì, bấm gì trên giao diện cũng phải chờ). fn(p) → giá trị cần giữ; trả bản sao nông."""
    st = f.stat()
    k = (str(f), kind)
    c = _summ.get(k)
    if c is None or c[0] != st.st_mtime_ns or c[1] != st.st_size:
        v = fn(json.loads(f.read_text(encoding="utf-8")))
        _summ[k] = c = (st.st_mtime_ns, st.st_size, v)
    v = c[2]
    return dict(v) if isinstance(v, dict) else v


def all_files() -> list[Path]:
    fs = sorted(PROJECTS.glob("*/project.json"), reverse=True)
    if len(_summ) > 6 * len(fs) + 400:          # video đã xóa hẳn → bỏ khỏi bộ nhớ đệm (giữ cả video trong thùng rác)
        live = {str(f) for f in fs} | {str(f) for f in (PROJECTS.parent / "trash").glob("*/project.json")}
        for k in [k for k in _summ if k[0] not in live]:
            _summ.pop(k, None)
    return fs


def check_state(p: dict) -> str:
    """👀 Bạn đã xem lại video đã xuất chưa: "seen" đã xem (hoặc đã đăng) · "new" chưa xem ·
    "changed" đã xem nhưng sau đó video bị xuất lại / làm lại → cần xem lại · "" chưa xuất video."""
    if p.get("posted"):
        return "seen"
    if not p.get("output"):
        return ""
    c = p.get("checked") or {}
    if not c:
        return "new"
    if c.get("output") == p["output"] and float(c.get("at") or 0) >= float(p.get("rendered_at") or 0):
        return "seen"
    return "changed"


def set_checked(pid: str, on: bool = True) -> dict:
    """👀 Đánh dấu đã xem (gắn với bản video đang có) / bỏ dấu."""
    import time

    def fn(pp):
        if not on:
            pp.pop("checked", None)
            return
        if not pp.get("output"):
            raise ValueError("video chưa xuất – xuất xong mới đánh dấu đã xem")
        pp["checked"] = {"at": time.time(), "output": pp["output"]}
    return update(pid, fn)


def _list_item(p: dict) -> dict:
    return {"id": p["id"], "title": p.get("title") or p.get("topic", ""), "check": check_state(p),
            "duration": p.get("duration"), "output": p.get("output", ""),
            # để hiện nhãn chủ đề ở danh sách bên trái
            "genre": p.get("genre") or "sports", "sport": p.get("sport") or "other",
            "lang": p.get("lang") or "ja", "topic": p.get("topic") or "",
            "story_type": p.get("story_type") or "auto", "platform": PF.of(p), **variant_info(p)}


def variant_info(p: dict) -> dict:
    """🔀 Đánh dấu biến thể: vgroup = id video gốc của nhóm, vno = bản số mấy (0 = video gốc), vangle = cách kể."""
    g = p.get("variant_group") or ""
    if not g:
        return {}
    ang = p.get("variant_angle") or ""
    if ang:
        from .variants import ANGLE
        ang = ANGLE.get(ang, (ang,))[0]
    return {"vgroup": g, "vno": int(p.get("variant_no") or 0), "vangle": ang}


def list_all() -> list[dict]:
    out = []
    for f in all_files():
        try:
            out.append(summary(f, "list", _list_item))
        except Exception:
            continue
    return out


def needs_media(s: dict) -> bool:
    """Cảnh còn thiếu ảnh / video. Cảnh võ đài sumo (⚪ có "bout") do tool tự vẽ → không cần."""
    if s.get("items"):
        return False
    b = s.get("bout")
    return not (isinstance(b, dict) and b.get("phase"))


def scene_plain_text(scene: dict) -> str:
    from .markup import strip
    return strip("".join(c.replace("\n", "") for c in scene.get("chunks", [])))


def scene_est_sec(scene: dict) -> float:
    if scene.get("duration"):
        return float(scene["duration"])
    # đếm theo chữ hiển thị (kanji + kana), không theo câu đọc (hiragana dài hơn nhiều)
    text = scene_plain_text(scene) or scene.get("tts") or ""
    return max(1.0, LG.est_seconds(text))


def video_ratio(p: dict) -> float:
    """Tỉ lệ video mong muốn của dự án (0.0–1.0)."""
    v = p.get("video_pct")
    return VIDEO_RATIO if v is None else max(0, min(100, int(v))) / 100


def rebalance(scenes: list[dict], ratio: float = VIDEO_RATIO, first_video: bool = False) -> None:
    """Chọn cảnh nào dùng video để video chiếm đúng tỉ lệ mong muốn (mặc định 30%).

    Ưu tiên cảnh có điểm hành động (action) cao. Cảnh bị khóa (locked_kind)
    thì giữ nguyên lựa chọn của người dùng.
    """
    total = sum(scene_est_sec(s) for s in scenes) or 1
    target = total * ratio
    locked_video = sum(scene_est_sec(s) for s in scenes
                       if s.get("locked_kind") and s.get("kind") == "video")
    free = [s for s in scenes if not s.get("locked_kind")]
    for s in free:
        s["kind"] = "image"
    acc = locked_video
    # cảnh đầu (hook) luôn là ẢNH đúng thời đó (+ nhãn năm to): clip trận đấu hiện đại ở giây đầu làm nền tảng
    # đẩy video cho fan highlight trẻ và người xem lướt qua ngay ở 0:01 (số liệu TikTok của bạn)
    if first_video and ratio > 0 and scenes and not scenes[0].get("locked_kind"):
        scenes[0]["kind"] = "video"      # kiểu ⚡ sự cố: cảnh đầu là chính khoảnh khắc gây sốc (video)
        acc += scene_est_sec(scenes[0])
    order = sorted((s for s in free if s is not scenes[0]),
                   key=lambda s: (-(s.get("action") or 0), scenes.index(s)))
    for s in order:
        d = scene_est_sec(s)
        if acc >= target:
            break
        # chỉ thêm nếu đưa tổng tới gần mục tiêu hơn
        if abs(acc + d - target) < abs(acc - target):
            s["kind"] = "video"
            acc += d


def ratio_info(scenes: list[dict]) -> dict:
    total = sum(scene_est_sec(s) for s in scenes) or 1
    vid = sum(scene_est_sec(s) for s in scenes if s.get("kind") == "video")
    return {"total": round(total, 1), "video": round(vid, 1),
            "video_pct": round(100 * vid / total), "image_pct": round(100 - 100 * vid / total)}
