"""📁 Chuyển tool sang ổ / folder khác (chuyen_folder.bat gọi file này).

COPY toàn bộ sang chỗ mới → so lại đủ file → sửa các đường dẫn cũ đã lưu → chạy thử thư viện ở chỗ mới.
KHÔNG BAO GIỜ xóa folder cũ: bạn tự xóa sau khi thấy chỗ mới chạy ổn.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = ".dang_chuyen"            # có file này ở chỗ mới = lần copy trước dở dang → chạy lại thì chép tiếp
SKIP = {"__pycache__", MARK}
SPARE = 500 * 1024 * 1024


def scan(root: Path) -> dict[str, int]:
    """đường dẫn tương đối → dung lượng"""
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in files:
            if f not in SKIP:
                p = Path(d) / f
                out[p.relative_to(root).as_posix()] = p.stat().st_size
    return out


def target(src: Path, text: str) -> Path:
    """Chỗ mới từ chữ bạn gõ. Gõ ổ đĩa / folder đang có đồ → tạo folder con cùng tên tool ở trong đó."""
    text = text.strip().strip('"').strip()
    if re.fullmatch(r"[A-Za-z]:?", text) and os.name == "nt":
        text = text[0] + ":\\"                      # gõ "D" hoặc "D:" → gốc ổ D
    if not text:
        raise ValueError("Chưa nhập chỗ mới.")
    dst = Path(text).expanduser()
    if not dst.is_absolute():
        raise ValueError("Hãy nhập đường dẫn đầy đủ, VD: D:\\ShortsMaker")
    dst = dst.resolve()

    def used(d):
        return d.exists() and any(d.iterdir()) and not (d / MARK).exists()
    if dst.is_file():
        raise ValueError(f"{dst} là 1 file, không phải folder.")
    if (dst != src and used(dst)) or dst == Path(dst.anchor):
        dst = dst / src.name
    if dst == src:
        raise ValueError("Chỗ mới trùng với chỗ hiện tại.")
    if src in dst.parents or dst in src.parents:
        raise ValueError("Chỗ mới không được nằm trong folder tool hiện tại (hoặc ngược lại).")
    if dst.is_file() or used(dst):
        raise ValueError(f"{dst} đã có đồ bên trong. Hãy chọn folder khác (tool không ghi đè lên đồ có sẵn).")
    return dst


def running() -> bool:
    """Tool đang mở (cổng 7860 trở đi)?"""
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for port in range(7860, 7865):
        try:
            with op.open(f"http://127.0.0.1:{port}/api/pause", timeout=0.5) as r:
                if "paused" in json.loads(r.read()):
                    return True
        except Exception:  # noqa: BLE001
            continue
    return False


def copy(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    (dst / MARK).write_text("Đang copy dở. Chạy lại chuyen_folder.bat ở folder cũ để chép tiếp.", encoding="utf-8")
    if os.name == "nt":          # robocopy có sẵn trong Windows: nhanh, chép tiếp được. Mã trả về từ 8 trở lên mới là lỗi
        r = subprocess.run(["robocopy", str(src), str(dst), "/E", "/R:2", "/W:2", "/MT:8", "/NFL", "/NDL", "/NP", "/NJH", "/NJS",
                            "/XD", "__pycache__"])
        if r.returncode >= 8:
            raise RuntimeError(f"Copy bị lỗi (robocopy {r.returncode}).")
    else:
        shutil.copytree(src, dst, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))


def fix_text(value: str, src: Path, dst: Path) -> str:
    """Đường dẫn nằm trong folder cũ → đổi sang folder mới; đường dẫn khác giữ nguyên."""
    v, old = value.strip().strip('"'), str(src)
    norm = (lambda s: s.replace("/", "\\").lower()) if os.name == "nt" else (lambda s: s)
    if norm(v) == norm(old) or norm(v).startswith(norm(old) + os.sep):
        return str(dst) + v[len(old):]
    return value


def fix_paths(src: Path, dst: Path) -> int:
    """Sửa đường dẫn đã lưu trong cài đặt và trong từng video (chỉ sửa ở CHỖ MỚI)."""
    n = 0
    jobs = [(dst / "settings.json", ("ready_dir", "youtube_cookies_file"))]
    jobs += [(f, ("exported", "exported_prev")) for d in ("projects", "trash") for f in (dst / d).glob("*/project.json")]
    for f, keys in jobs:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ch = {k: fix_text(data[k], src, dst) for k in keys if isinstance(data.get(k), str) and data[k]}
        ch = {k: v for k, v in ch.items() if v != data[k]}
        if ch:
            data.update(ch)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(f)
            n += len(ch)
    return n


def try_python(dst: Path) -> str:
    """Chạy thử thư viện bằng Python ở chỗ mới. Trả về lỗi, rỗng nếu ổn."""
    py = dst / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        return "không có .venv (chưa cài thư viện)"
    code = "import sys, fastapi, yt_dlp, numpy, soundfile, torch; print(sys.prefix)"
    try:
        r = subprocess.run([str(py), "-c", code], cwd=dst, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode:
        return (r.stderr.strip().splitlines() or ["không rõ lỗi"])[-1]
    return ""


def move(src: Path, dst: Path) -> None:
    print("\n[1/4] Đang đếm dung lượng...", flush=True)
    files = scan(src)
    size = sum(files.values())
    disk = next(d for d in (dst, *dst.parents) if d.exists())
    have = sum(scan(dst).values()) if dst.exists() else 0
    free = shutil.disk_usage(disk).free
    print(f"      {len(files):,} file, {size / 1e9:.1f} GB · chỗ mới còn trống {free / 1e9:.1f} GB")
    if free + have < size + SPARE:
        raise RuntimeError("Chỗ mới không đủ dung lượng trống.")
    print("[2/4] Đang copy (nhiều video thì mất vài phút tới vài chục phút, đừng tắt cửa sổ)...", flush=True)
    copy(src, dst)
    print("[3/4] Đang so lại từng file...", flush=True)
    new = scan(dst)
    bad = [f for f, s in files.items() if new.get(f) != s]
    if bad:
        raise RuntimeError(f"{len(bad)} file chưa copy đủ, VD: {', '.join(bad[:3])}. Chạy lại để chép tiếp.")
    n = fix_paths(src, dst)
    (dst / MARK).unlink(missing_ok=True)
    print(f"      Đủ {len(files):,} file" + (f", đã đổi {n} đường dẫn cũ sang chỗ mới." if n else "."))
    print("[4/4] Đang chạy thử thư viện ở chỗ mới...", flush=True)
    err = try_python(dst)
    if err:
        print(f"      ⚠️ Thư viện chưa chạy được: {err}\n      → Sang folder mới, xóa thư mục .venv rồi chạy install.bat.")
    else:
        print("      Thư viện chạy tốt, không phải cài lại.")
    print(f"\n✅ XONG. Tool mới ở: {dst}\n"
          "   1. Mở folder đó, bấm kiem_tra.bat rồi run.bat, làm thử 1 video.\n"
          f"   2. Ổn hết rồi bạn tự xóa folder cũ: {src}\n"
          "   Từ giờ chỉ dùng folder mới (làm video ở cả 2 nơi thì dữ liệu không gộp lại).")


def main() -> int:
    print(f"==== CHUYỂN TOOL SANG CHỖ KHÁC ====\nĐang ở: {ROOT}")
    print("Tool sẽ COPY sang chỗ mới, folder cũ giữ nguyên.\n")
    if running():
        print("⚠️ Tool đang mở. Đợi video chạy xong, đóng cửa sổ run.bat rồi chạy lại file này.")
        return 1
    try:
        dst = target(ROOT, sys.argv[1] if len(sys.argv) > 1 else input("Nhập chỗ mới (VD: D  hoặc  D:\\ShortsMaker): "))
        print(f"\nSẽ copy tới: {dst}")
        if len(sys.argv) < 2 and input("Đúng chưa? Gõ y rồi Enter để bắt đầu: ").strip().lower() not in ("y", "yes", "c", "co", "có"):
            print("Đã hủy, chưa copy gì.")
            return 1
        move(ROOT, dst)
        return 0
    except KeyboardInterrupt:
        print("\nĐã dừng. Folder cũ vẫn nguyên; chạy lại để chép tiếp.")
    except (OSError, ValueError, RuntimeError) as e:
        print(f"\n❌ {e}\n   Folder cũ vẫn nguyên vẹn.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
