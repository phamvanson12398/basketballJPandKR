"""💾 Sao lưu & chuyển máy.

Gói "nhẹ" (mặc định, vài MB): mọi thứ để máy mới KHÔNG gợi ý lại content cũ và dùng ngay như máy cũ
  – lịch sử video đã làm (made_history), ý tưởng đã gợi ý (idea_history), content của mọi video (project.json, không kèm ảnh/video),
  – cài đặt, mẫu kênh, giọng mẫu, nhạc nền của bạn, thư viện kịch bản mẫu, gợi ý mỗi ngày, 📰 báo đã làm.
Gói "đầy đủ": thêm ảnh / video / giọng đọc / video đã xuất của từng video (rất nặng).
KHÔNG sao lưu: cookie / phiên đăng nhập Google, YouTube (máy mới đăng nhập lại), thư mục thùng rác, font (tự tải lại).

Khôi phục = gộp vào máy mới, không ghi đè video đang có: video trùng mã thì bỏ qua, lịch sử thì gộp.
"""
import io
import json
import time
import zipfile
from pathlib import Path

from .config import LIBRARY, PROJECTS, ROOT, SETTINGS_FILE

BACKUPS = LIBRARY / "backups"
# file trong library/ được sao lưu (json lịch sử / cài đặt)
LIB_FILES = ("made_history.json", "idea_history.json", "presets.json", "reference_scripts.json",
             "reference_scripts_deleted.json", "daily_ideas.json", "news_auto.json", "hot_news.json",
             "video_stats.json",
             "made_history_facebook.json", "idea_history_facebook.json", "video_stats_facebook.json")     # 📘 lịch sử riêng của Facebook
LIB_DIRS = ("voices", "bgm")
SKIP_SETTINGS = ()        # (cài đặt được giữ nguyên hết; đường dẫn thư mục chờ đăng xử lý khi khôi phục)
HEAVY_SKIP = ("render", ".thumbs")  # thư mục tạm khi xuất video, ảnh nhỏ xem trước (tự tạo lại) – không cần


def _iter_files(full: bool):
    """(đường dẫn thật, tên trong file zip)"""
    if SETTINGS_FILE.exists():
        yield SETTINGS_FILE, "settings.json"
    for name in LIB_FILES:
        f = LIBRARY / name
        if f.exists():
            yield f, f"library/{name}"
    for d in LIB_DIRS:
        for f in sorted((LIBRARY / d).rglob("*")):
            if f.is_file() and f.name != ".gitkeep" and f.suffix != ".pt":     # .pt: bộ nhớ đệm giọng, máy mới tự tạo lại
                yield f, f"library/{d}/{f.relative_to(LIBRARY / d).as_posix()}"
    for pj in sorted(PROJECTS.glob("*/project.json")):
        pdir = pj.parent
        if not full:
            yield pj, f"projects/{pdir.name}/project.json"
            continue
        for f in sorted(pdir.rglob("*")):
            rel = f.relative_to(pdir)
            if f.is_file() and rel.parts[0] not in HEAVY_SKIP:
                yield f, f"projects/{pdir.name}/{rel.as_posix()}"


def create(full: bool = False, log=print) -> Path:
    from .extras import made_history
    made_history()                       # cập nhật sổ video đã làm trước khi gói
    BACKUPS.mkdir(parents=True, exist_ok=True)
    out = BACKUPS / f"shorts-backup-{time.strftime('%Y%m%d-%H%M')}{'-full' if full else ''}.zip"
    tmp = out.with_suffix(".part")
    n = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for f, arc in _iter_files(full):
            comp = zipfile.ZIP_STORED if f.suffix.lower() in (".mp4", ".jpg", ".jpeg", ".png", ".webp", ".m4a", ".mp3") \
                else zipfile.ZIP_DEFLATED
            z.write(f, arc, compress_type=comp)
            n += 1
        z.writestr("backup.json", json.dumps({"made": time.time(), "full": full, "files": n,
                                              "projects": len(list(PROJECTS.glob('*/project.json')))}))
    tmp.replace(out)
    log(f"💾 Đã sao lưu {n} file → {out}")
    return out


def _merge_list(cur: list, new: list, key) -> list:
    seen = {key(x) for x in cur}
    return cur + [x for x in new if key(x) not in seen]


def restore(data: bytes | Path) -> dict:
    """Gộp file sao lưu vào máy này. Trả về thống kê."""
    with zipfile.ZipFile(io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data) as zf:
        return _restore(zf)


def _restore(zf: zipfile.ZipFile) -> dict:
    names = zf.namelist()
    if "backup.json" not in names:
        raise ValueError("Không phải file sao lưu của tool (thiếu backup.json)")
    st = {"projects": 0, "projects_skipped": 0, "voices": 0, "bgm": 0, "history": 0, "settings": False}
    root = ROOT.resolve()
    # 1) video: chỉ thêm video chưa có (không ghi đè)
    pids = sorted({n.split("/")[1] for n in names if n.startswith("projects/") and n.count("/") >= 2
                   and ".." not in n and n.split("/")[1].strip(".")})
    for pid in pids:
        if (PROJECTS / pid).exists():
            st["projects_skipped"] += 1
            continue
        for n in names:
            if n.startswith(f"projects/{pid}/") and not n.endswith("/"):
                dst = (ROOT / n).resolve()
                if root not in dst.parents:          # chặn đường dẫn lạ trong file zip
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(zf.read(n))
        st["projects"] += 1
    # 2) giọng mẫu / nhạc nền: thêm file chưa có
    for d in LIB_DIRS:
        for n in names:
            if n.startswith(f"library/{d}/") and not n.endswith("/"):
                dst = (ROOT / n).resolve()
                if root not in dst.parents or dst.exists():
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(zf.read(n))
                if dst.suffix.lower() != ".txt":
                    st[d] += 1
    # 3) lịch sử / mẫu kênh / thư viện kịch bản: gộp danh sách
    keys = {"made_history.json": lambda x: x.get("id"), "idea_history.json": lambda x: (x.get("title"), x.get("subject")),
            "presets.json": lambda x: x.get("name"), "video_stats.json": lambda x: x.get("id"), "reference_scripts.json": lambda x: x.get("id"),
            "reference_scripts_deleted.json": lambda x: x if isinstance(x, str) else json.dumps(x, sort_keys=True)}
    keys.update({k.replace(".json", "_facebook.json"): v for k, v in list(keys.items())})
    for name in LIB_FILES:
        arc = f"library/{name}"
        if arc not in names:
            continue
        new = json.loads(zf.read(arc).decode("utf-8"))
        f = LIBRARY / name
        cur = None
        if f.exists():
            try:
                cur = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                cur = None
        if name == "news_auto.json" and isinstance(cur, dict) and isinstance(new, dict):
            cur["used_urls"] = list(dict.fromkeys((cur.get("used_urls") or []) + (new.get("used_urls") or [])))
            merged = cur
        elif isinstance(cur, list) and isinstance(new, list) and name in keys:
            merged = _merge_list(cur, new, keys[name])
            st["history"] += len(merged) - len(cur)
        elif cur is None:
            merged = new
            st["history"] += len(new) if isinstance(new, list) else 0
        else:
            continue          # file đang có trên máy này (daily_ideas…) – giữ nguyên
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
    # 4) cài đặt: lấy của máy cũ, trừ đường dẫn thư mục chờ đăng không tồn tại trên máy này
    if "settings.json" in names:
        from .config import DEFAULT_SETTINGS, load_settings
        old = json.loads(zf.read("settings.json").decode("utf-8"))
        cur = load_settings()
        rd = str(old.get("ready_dir") or "")
        if rd and not Path(rd).exists():
            old["ready_dir"] = cur.get("ready_dir", "")
        merged = dict(cur)
        merged.update({k: v for k, v in old.items() if k in DEFAULT_SETTINGS})
        SETTINGS_FILE.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        st["settings"] = True
    return st
