"""Đồ dùng chung cho các test."""
import shutil
import unittest

from app import config as C
from app import project as P


def log(msg, progress=None):
    pass


def text(n: int, i: int = 0) -> str:
    """Câu tiếng Nhật giả dài n chữ, mỗi cảnh khác nhau."""
    return (f"第{i}話の" + "選手は毎日練習を続けた" * 20)[:n]


def make(n_scenes=10, chars=30, sec=None, images=False, **kw) -> dict:
    """Tạo 1 video giả đã có content (và giọng đọc nếu có sec)."""
    p = P.create(kw.pop("title", "テスト"), "topic", kw.pop("duration", 60), sport=kw.pop("sport", "baseball"), lang=kw.pop("lang", "ja"),
                 genre=kw.pop("genre", "sports"))

    def apply(pp):
        pp["scenes"] = [{"id": f"s{i + 1:02d}", "chunks": [text(chars, i)], "tts": text(chars, i), "kind": "image", "who": "山田太郎",
                         **({"audio": f"audio/s{i + 1:02d}.wav", "duration": sec} if sec else {}),
                         **({"items": [{"kind": "image", "file": "x.jpg"}]} if images else {})} for i in range(n_scenes)]
        pp["script_approved"] = True
        pp.update(kw)
    return P.update(p["id"], apply)


class Case(unittest.TestCase):
    """Mỗi test bắt đầu với thư mục video trống và cài đặt mặc định."""

    def setUp(self):
        assert "shorts_test_" in str(C.PROJECTS)          # không bao giờ xóa nhầm video thật
        for d in C.PROJECTS.iterdir():
            shutil.rmtree(d, ignore_errors=True)
        C.SETTINGS_FILE.unlink(missing_ok=True)
        for f in ("video_stats", "made_history", "idea_history", "roster"):
            for x in ("", "_facebook"):
                (C.LIBRARY / f"{f}{x}.json").unlink(missing_ok=True)
        P._summ.clear()
