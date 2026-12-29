"""🗂️ Tổng quan: nút mở mỗi video đã tích ở 1 tab (link /?p=<mã> mở thẳng video)."""
from pathlib import Path

from app import main

from .helpers import Case

ST = Path(main.__file__).parent / "static"


class OpenTabs(Case):
    def test_nut_va_link(self):
        html, js = (ST / "index.html").read_text(encoding="utf-8"), (ST / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="boardOpenTabs"', html)
        self.assertIn("window.open(`/?p=${encodeURIComponent(id)}`, '_blank')", js)
        self.assertIn("new URLSearchParams(location.search).get('p')", js)      # tab mới tự mở đúng video
        self.assertNotIn('id="boardOpenTabs" data-bulk', html)                    # không gửi lên /api/board/bulk
