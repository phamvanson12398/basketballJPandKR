"""📁 Tool bị copy / chuyển sang folder khác → tự đổi các đường dẫn cũ đã lưu (thư mục chờ đăng, cookie YouTube, video đã xuất).

Chạy mỗi lần mở tool và trong setup.bat. Biết folder cũ nhờ library/tool_path.txt (ghi lại chỗ đang đứng mỗi lần chạy);
lần đầu chưa có file này thì đọc trong .venv (Python ghi lại folder lúc cài). Chỉ sửa file ở folder ĐANG ĐỨNG."""
import json
import os
import re
from pathlib import Path

from .config import LIBRARY, ROOT, SETTINGS_FILE

MARK = LIBRARY / "tool_path.txt"


def _norm(s: str) -> str:
    s = s.replace("/", "\\").lower() if os.name == "nt" else s
    return s.rstrip("\\/")


def old_roots() -> list[str]:
    """Các folder tool từng đứng (khác chỗ hiện tại)."""
    out = []
    try:
        out.append(MARK.read_text(encoding="utf-8").strip())
    except (OSError, UnicodeError):
        pass
    try:
        m = re.search(r"^command\s*=.*?-m venv (?:--\S+ )*(.+?)[\\/]\.venv\s*$",
                      (ROOT / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace"), re.M)
        out += [m[1].strip().strip('"')] if m else []
    except OSError:
        pass
    # đường dẫn quá ngắn (VD "C:\") thì bỏ qua: sẽ khớp nhầm mọi thứ
    return [x for x in dict.fromkeys(out) if len(_norm(x)) > 3 and _norm(x) != _norm(str(ROOT))]


def fix_text(value: str, old: str) -> str:
    """Đường dẫn nằm trong folder cũ → folder hiện tại; đường dẫn khác giữ nguyên."""
    v, old = value.strip().strip('"'), old.rstrip("\\/")
    if _norm(v) == _norm(old) or _norm(v).startswith(_norm(old) + os.sep):
        return str(ROOT) + v[len(old):]
    return value


def fix() -> int:
    """Sửa đường dẫn cũ rồi ghi nhớ chỗ hiện tại. Trả về số đường dẫn đã sửa."""
    n, roots = 0, old_roots()
    todo = [(SETTINGS_FILE, ("ready_dir", "youtube_cookies_file"))]
    todo += [(f, ("exported", "exported_prev")) for d in ("projects", "trash") for f in (ROOT / d).glob("*/project.json")]
    for f, keys in todo if roots else ():
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ch = {}
        for k in keys:
            v = data.get(k) if isinstance(data, dict) else None
            for old in roots if isinstance(v, str) and v else ():
                if fix_text(v, old) != v:
                    ch[k] = fix_text(v, old)
                    break
        if ch:
            data.update(ch)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(f)
            n += len(ch)
    if roots or not MARK.exists():
        MARK.write_text(str(ROOT), encoding="utf-8")
    return n


def check() -> int:
    """setup.bat gọi: sửa đường dẫn + thử thư viện. Trả về 0 = ổn, 2 = cần chạy install.bat."""
    n = fix()
    vids = len(list((ROOT / "projects").glob("*/project.json")))
    print(f"Folder tool: {ROOT}\nThấy {vids} video" + (f", đã đổi {n} đường dẫn cũ sang folder này." if n else "."), flush=True)
    print("Đang thử thư viện (khoảng 10–30 giây)...", flush=True)
    try:
        import fastapi  # noqa: F401
        import numpy  # noqa: F401
        import omnivoice  # noqa: F401
        import soundfile  # noqa: F401
        import torch  # noqa: F401
        import yt_dlp  # noqa: F401
    except Exception as e:  # noqa: BLE001
        print(f"⚠️ Thư viện chưa đủ: {e}")
        return 2
    print("✅ Thư viện chạy tốt, không phải cài lại.")
    return 0


if __name__ == "__main__":
    raise SystemExit(check())
