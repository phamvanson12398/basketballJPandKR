"""Nhận diện khuôn mặt (giữ mặt khi cắt ảnh vào khung) + dấu vân tay ảnh (bỏ ảnh trùng).

Mặt: model YuNet của OpenCV (app/models/face_detection_yunet_2023mar.onnx, 230KB, giấy phép MIT –
https://github.com/opencv/opencv_zoo). Thiếu file thì tự tải lại; không tải được thì bỏ qua (cắt kiểu cũ).
Trùng ảnh: dHash 64 bit – cùng 1 tấm ảnh dù khác link / khác cỡ / nén khác vẫn ra gần giống nhau.
"""
import hashlib
import threading
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = Path(__file__).parent / "models" / "face_detection_yunet_2023mar.onnx"
MODEL_URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
             "face_detection_yunet/face_detection_yunet_2023mar.onnx")
MODEL_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
DETECT_SIDE = 640          # thu nhỏ ảnh về cạnh dài này để dò mặt (nhanh, đủ chính xác)
DUP_BITS = 8               # 2 ảnh lệch ≤ 8/64 bit → coi là cùng 1 ảnh

_lock = threading.Lock()
_det = None
_broken = False


def _ensure_model() -> bool:
    if MODEL.exists() and MODEL.stat().st_size > 100_000:
        return True
    try:
        import requests
        r = requests.get(MODEL_URL, timeout=60)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != MODEL_SHA:
            return False
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        MODEL.write_bytes(r.content)
        return True
    except Exception:  # noqa: BLE001
        return False


def detect(im: Image.Image, min_score: float = 0.7) -> list[tuple[float, float, float, float, float]]:
    """Các khuôn mặt trong ảnh: (x, y, w, h, độ chắc) theo pixel của ảnh gốc. Lỗi / thiếu model → []."""
    global _det, _broken
    if _broken:
        return []
    try:
        import cv2
        try:
            cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        _broken = True
        return []
    sc = min(1.0, DETECT_SIDE / max(im.width, im.height, 1))
    small = im.convert("RGB").resize((max(1, round(im.width * sc)), max(1, round(im.height * sc))))
    bgr = np.ascontiguousarray(np.asarray(small)[:, :, ::-1])
    with _lock:
        if _det is None:
            if not hasattr(cv2, "FaceDetectorYN") or not _ensure_model():
                _broken = True
                return []
            try:
                _det = cv2.FaceDetectorYN.create(str(MODEL), "", (small.width, small.height), min_score, 0.3, 50)
            except Exception:  # noqa: BLE001
                _broken = True
                return []
        try:
            _det.setInputSize((small.width, small.height))
            _det.setScoreThreshold(min_score)
            _, faces = _det.detect(bgr)
        except Exception:  # noqa: BLE001
            return []
    if faces is None:
        return []
    out = []
    for f in faces:
        x, y, w, h, s = float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[-1])
        if w * h < 12 * 12:
            continue
        out.append((x / sc, y / sc, w / sc, h / sc, s))
    return sorted(out, key=lambda t: -t[2] * t[3])


def main_faces(im: Image.Image) -> list[tuple[float, float, float, float, float]]:
    """Mặt chính: mặt to nhất + các mặt không nhỏ hơn 40% mặt to nhất (người đứng cạnh, không lấy khán giả)."""
    faces = detect(im)
    if not faces:
        return []
    big = faces[0][2] * faces[0][3]
    return [f for f in faces if f[2] * f[3] >= 0.4 * big]


def face_crop(im_w: int, im_h: int, cw: int, ch: int, faces) -> tuple[int, int] | None:
    """Vị trí cắt khung cw x ch giữ trọn mặt: mặt nằm giữa theo chiều ngang, khoảng 1/3 từ trên xuống."""
    if not faces:
        return None
    x0 = min(f[0] for f in faces)
    y0 = min(f[1] for f in faces)
    x1 = max(f[0] + f[2] for f in faces)
    y1 = max(f[1] + f[3] for f in faces)
    if x1 - x0 > cw or y1 - y0 > ch:      # nhiều mặt quá rộng → giữ mặt to nhất
        f = faces[0]
        x0, y0, x1, y1 = f[0], f[1], f[0] + f[2], f[1] + f[3]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    x = round(cx - cw / 2)
    y = round(cy - ch * 0.38)
    x = min(max(0, x), max(0, im_w - cw))
    y = min(max(0, y), max(0, im_h - ch))
    return x, y


def focus(path: Path) -> dict:
    """Thông tin mặt của 1 ảnh (để xem trước đúng chỗ cắt + xếp ảnh có mặt rõ lên trước):
    {"face": có mặt không, "cut": mặt sát mép trên (dễ bị mất đầu), "fx", "fy": tâm mặt (0–1)}."""
    try:
        im = Image.open(path)
        im.load()
    except Exception:  # noqa: BLE001
        return {}
    faces = main_faces(im)
    if not faces:
        return {"face": False}
    f = faces[0]
    return {"face": True, "cut": f[1] < im.height * 0.02,
            "fx": round((f[0] + f[2] / 2) / im.width, 3), "fy": round((f[1] + f[3] / 2) / im.height, 3)}


# ---------------------------------------------------------------- ảnh trùng
def dhash(path: Path) -> int | None:
    try:
        a = np.asarray(Image.open(path).convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
    except Exception:  # noqa: BLE001
        return None
    bits = (a[:, 1:] > a[:, :-1]).ravel()
    return int("".join("1" if b else "0" for b in bits), 2)


def same(a: int, b: int) -> bool:
    return bin(a ^ b).count("1") <= DUP_BITS


def is_dup(path: Path, used: set) -> bool:
    """Ảnh vừa tải trùng ảnh đã dùng (trong cảnh này hoặc cảnh khác) → True (và xóa file).
    Không trùng → ghi dấu vân tay vào `used` (dạng ("dh", số)) để các ảnh sau so với nó."""
    h = dhash(path)
    if h is None:
        return False
    if any(isinstance(u, tuple) and u[0] == "dh" and same(h, u[1]) for u in used):
        Path(path).unlink(missing_ok=True)
        return True
    used.add(("dh", h))
    return False
