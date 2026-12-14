"""Chạy tác vụ nặng (viết content, đọc giọng, tìm ảnh, xuất video) ở nền.

⏹ Dừng hẳn 1 tác vụ (`cancel`): tắt luôn các chương trình con nó đang chạy (ffmpeg, Claude, yt-dlp…)
và dừng tác vụ ở lần ghi nhật ký kế tiếp – kể cả khi đang ⏸ tạm dừng tất cả.
"""
import subprocess
import threading
import time
import traceback

from . import pause

try:
    import psutil
except Exception:  # noqa: BLE001
    psutil = None

_jobs: dict[str, dict] = {}
_lock = threading.Lock()
_procs: dict[str, list] = {}         # video → các chương trình con tác vụ của nó đã mở
_tl = threading.local()


class Cancelled(BaseException):
    """Tác vụ bị ⏹ dừng hẳn (BaseException: không bị các `except Exception` trong bước làm nuốt mất)."""


# ghi nhớ chương trình con nào do tác vụ nào mở (để ⏹ dừng đúng video đó, không đụng video khác)
_orig_popen_init = subprocess.Popen.__init__


def _popen_init(self, *a, **k):
    _orig_popen_init(self, *a, **k)
    pid = getattr(_tl, "pid", None)
    if pid:
        with _lock:
            _procs.setdefault(pid, []).append(self)
            if (_jobs.get(pid) or {}).get("cancel"):
                kill = True
            else:
                kill = False
        if kill:
            _kill(self)


subprocess.Popen.__init__ = _popen_init


def _kill(proc) -> None:
    if proc.poll() is not None:
        return
    pids = [proc.pid]
    try:
        if psutil is not None:
            kids = psutil.Process(proc.pid).children(recursive=True)
            for k in kids:
                pids.append(k.pid)
                try:
                    k.kill()
                except Exception:  # noqa: BLE001
                    pass
        proc.kill()
    except Exception:  # noqa: BLE001
        pass
    pause.forget(pids)


def get(pid: str) -> dict:
    with _lock:
        j = _jobs.get(pid)
        return dict({k: v for k, v in j.items() if k != "then"}, log=list(j["log"][-200:])) if j \
            else {"status": "idle", "log": []}


def running(pid: str) -> bool:
    with _lock:
        j = _jobs.get(pid)
        return bool(j and j["status"] == "running")


def running_ids() -> list[str]:
    with _lock:
        return [p for p, j in _jobs.items() if j["status"] == "running"]


def cancel(pid: str, then=None) -> bool:
    """⏹ Dừng hẳn tác vụ của video `pid`. `then`: việc làm ngay sau khi tác vụ dừng xong (VD xóa video)."""
    with _lock:
        j = _jobs.get(pid)
        live = bool(j and j["status"] == "running")
        if live:
            j["cancel"] = True
            if then:
                j.setdefault("then", []).append(then)
            procs = list(_procs.get(pid, []))
    if not live:
        if then:
            then()
        return False
    for pr in procs:
        _kill(pr)
    return True


def wait(pid: str, timeout: float) -> bool:
    """Chờ tác vụ của video dừng hẳn; True = đã dừng."""
    end = time.time() + timeout
    while running(pid):
        if time.time() > end:
            return False
        time.sleep(0.1)
    return True


def start(pid: str, name: str, fn, *args, **kwargs) -> dict:
    with _lock:
        if pid in _jobs and _jobs[pid]["status"] == "running":
            raise RuntimeError("Đang có tác vụ khác chạy, đợi xong đã nhé.")
        job = {"name": name, "status": "running", "progress": 0.0, "log": [], "started": time.time(),
               "error": ""}
        _jobs[pid] = job

    def _append(msg: str):
        with _lock:
            job["log"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        print(f"[{pid}] {msg}", flush=True)

    def log(msg: str, progress: float | None = None):
        if job.get("cancel"):
            raise Cancelled()
        pause.checkpoint(lambda: job.get("cancel"))   # ⏸ đang tạm dừng khẩn cấp → đứng chờ tới khi bấm ▶ Tiếp tục
        if job.get("cancel"):
            raise Cancelled()
        with _lock:
            if progress is not None:
                job["progress"] = max(0.0, min(1.0, progress))
        _append(msg)

    def run():
        _tl.pid = pid
        try:
            fn(pid, log, *args, **kwargs)
            with _lock:
                job["status"] = "done"
                job["progress"] = 1.0
            _append("Xong ✅")
        except Cancelled:
            with _lock:
                job["status"] = "stopped"
            _append("⏹ Đã dừng hẳn")
        except Exception as e:  # noqa: BLE001
            if job.get("cancel"):           # lỗi do chương trình con vừa bị tắt → coi là đã dừng
                with _lock:
                    job["status"] = "stopped"
                _append("⏹ Đã dừng hẳn")
            else:
                traceback.print_exc()
                with _lock:
                    job["status"] = "error"
                    job["error"] = str(e)
                _append(f"LỖI: {e}")
        finally:
            _tl.pid = None
            with _lock:
                _procs.pop(pid, None)
                thens = job.pop("then", [])
            for t in thens:
                try:
                    t()
                except Exception:  # noqa: BLE001
                    traceback.print_exc()

    threading.Thread(target=run, daemon=True).start()
    return get(pid)
