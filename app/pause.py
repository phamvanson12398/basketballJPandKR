"""⏸ Tạm dừng khẩn cấp toàn bộ tool / ▶ Tiếp tục đúng chỗ đang dừng.

Khi tạm dừng:
- mọi tác vụ đang chạy (viết content, đọc giọng, tìm ảnh, xuất video…) đứng lại ở lần ghi nhật ký kế tiếp
  (đọc giọng: hết cảnh đang đọc; tìm ảnh: hết ảnh đang tải…);
- các chương trình con đang chạy (ffmpeg xuất video, Claude, yt-dlp, trình duyệt tìm ảnh) bị "đóng băng" ngay
  (cần thư viện psutil; thiếu thì chúng chạy nốt phần đang làm rồi mới đứng);
- hàng đợi tự chạy và 🌅 ý tưởng mỗi ngày không bắt đầu việc mới.
Bấm tiếp tục → mọi thứ chạy tiếp từ đúng chỗ đó.
"""
import os
import threading
import time

try:
    import psutil
except Exception:  # noqa: BLE001
    psutil = None

_run = threading.Event()
_run.set()
_lock = threading.Lock()
_frozen: dict[int, object] = {}      # pid → psutil.Process đã đóng băng
_state = {"since": 0.0, "last_resume": 0.0}
SKIP = ("explorer", "open", "xdg-open", "finder")   # cửa sổ mở thư mục: không đụng vào


def paused() -> bool:
    return not _run.is_set()


def status() -> dict:
    return {"paused": paused(), "since": _state["since"], "last_resume": _state["last_resume"],
            "frozen": len(_frozen), "can_freeze": psutil is not None}


def checkpoint(stop=None) -> None:
    """Gọi trong lúc làm việc: đang tạm dừng thì đứng chờ ở đây tới khi bấm tiếp tục
    (hoặc tới khi `stop()` báo việc này bị ⏹ dừng hẳn / xóa)."""
    if stop is None:
        _run.wait()
        return
    while not _run.wait(0.5):
        if stop():
            return


def forget(pids) -> None:
    """Chương trình con đã bị tắt hẳn → bỏ khỏi danh sách đóng băng."""
    with _lock:
        for p in pids:
            _frozen.pop(p, None)


def paused_during(started: float) -> bool:
    """Từ lúc `started` tới giờ có lần tạm dừng nào không (bước lỗi vì quá giờ chờ do đóng băng → cho chạy lại)."""
    return paused() or _state["last_resume"] >= started


def _freeze_children() -> None:
    if psutil is None:
        return
    try:
        kids = psutil.Process(os.getpid()).children(recursive=True)
    except Exception:  # noqa: BLE001
        return
    for k in kids:
        if k.pid in _frozen:
            continue
        try:
            if any(k.name().lower().startswith(s) for s in SKIP):
                continue
            k.suspend()
            _frozen[k.pid] = k
        except Exception:  # noqa: BLE001
            pass


def _watch() -> None:
    while paused():          # chương trình con mới mở trong lúc dừng → đóng băng luôn
        with _lock:
            if paused():
                _freeze_children()
        time.sleep(1)


def pause() -> dict:
    with _lock:
        if paused():
            return status()
        _run.clear()
        _state["since"] = time.time()
        _freeze_children()
    threading.Thread(target=_watch, daemon=True, name="pause-watch").start()
    return status()


def resume() -> dict:
    with _lock:
        for k in list(_frozen.values()):
            try:
                k.resume()
            except Exception:  # noqa: BLE001
                pass
        _frozen.clear()
        _state["last_resume"] = time.time()
        _state["since"] = 0.0
        _run.set()
    return status()
