"""✅ Bộ kiểm tra tự động. Chạy: bấm đúp kiem_tra.bat, hoặc  python -m unittest discover -s tests -t .

An toàn: mọi thứ ghi vào 1 thư mục tạm (không đụng projects / library / settings.json thật) và mọi lệnh gọi AI bị chặn
(test nào cần câu trả lời của AI thì tự đưa câu trả lời giả) → không tốn lượt Claude, không cần GPU, không cần mạng.
File này phải chạy TRƯỚC khi nạp các module khác trong app/.
"""
import atexit
import shutil
import sys
import tempfile
from pathlib import Path

REAL_ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="shorts_test_")).resolve()

assert not any(m.startswith("app.") and m != "app.config" for m in sys.modules), "tests phải được nạp trước app"
from app import config as C  # noqa: E402

REAL_FONTS = C.FONTS
C.ROOT = TMP
C.PROJECTS, C.LIBRARY, C.FONTS = TMP / "projects", TMP / "library", TMP / "fonts"
C.VOICES, C.BGM = C.LIBRARY / "voices", C.LIBRARY / "bgm"
C.SETTINGS_FILE = TMP / "settings.json"
for _d in (C.PROJECTS, C.VOICES, C.BGM, C.FONTS):
    _d.mkdir(parents=True, exist_ok=True)

from app import claude_cli  # noqa: E402


def _blocked(*a, **k):
    raise AssertionError("Test không được gọi AI thật")


claude_cli.ask = claude_cli.run_agy = _blocked
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
