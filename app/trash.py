"""🗑️ Thùng rác: xóa video = chuyển thư mục video vào trash/ (giữ 30 ngày), khôi phục được.
Quá 30 ngày thì tự xóa hẳn (dọn khi mở / xem thùng rác)."""
import json
import shutil
import time

from . import project as P
from .config import ROOT

TRASH = ROOT / "trash"
KEEP_DAYS = 30


def _meta(d) -> dict:
    try:
        return json.loads((d / "trash.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def move(pid: str) -> None:
    """Chuyển video vào thùng rác (thay cho xóa hẳn)."""
    src = P.pdir(pid)
    if not src.exists():
        return
    TRASH.mkdir(exist_ok=True)
    dst = TRASH / pid
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.move(str(src), str(dst))
    (dst / "trash.json").write_text(json.dumps({"deleted_at": time.time()}), encoding="utf-8")


def purge_old() -> int:
    if not TRASH.exists():
        return 0
    n, limit = 0, time.time() - KEEP_DAYS * 86400
    for d in TRASH.iterdir():
        if d.is_dir() and (_meta(d).get("deleted_at") or d.stat().st_mtime) < limit:
            shutil.rmtree(d, ignore_errors=True)
            n += 1
    return n


def items() -> list[dict]:
    purge_old()
    out = []
    if not TRASH.exists():
        return out
    for d in TRASH.iterdir():
        f = d / "project.json"
        if not f.exists():
            continue
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            p = {}
        t = _meta(d).get("deleted_at") or d.stat().st_mtime
        out.append({"id": d.name, "title": p.get("title") or d.name, "lang": p.get("lang") or "ja",
                    "sport": p.get("sport") or "", "genre": p.get("genre") or "", "deleted_at": t,
                    "days_left": max(0, KEEP_DAYS - int((time.time() - t) // 86400)),
                    "has_video": bool(p.get("output"))})
    return sorted(out, key=lambda x: -x["deleted_at"])


def restore(pid: str) -> str:
    src = TRASH / pid
    if not (src / "project.json").exists():
        raise FileNotFoundError("Không thấy video này trong thùng rác")
    new = pid
    k = 2
    while P.pdir(new).exists():          # đã có video cùng mã → khôi phục với mã mới
        new = f"{pid}-{k}"
        k += 1
    (src / "trash.json").unlink(missing_ok=True)
    shutil.move(str(src), str(P.pdir(new)))
    if new != pid:
        P.update(new, lambda p: p.__setitem__("id", new))
    return new


def remove(pid: str | None = None) -> int:
    """Xóa hẳn 1 video (pid) hoặc dọn sạch thùng rác (pid=None)."""
    if not TRASH.exists():
        return 0
    targets = [TRASH / pid] if pid else [d for d in TRASH.iterdir() if d.is_dir()]
    for d in targets:
        shutil.rmtree(d, ignore_errors=True)
    return len(targets)
