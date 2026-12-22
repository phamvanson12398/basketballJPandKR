"""🧩 Mọi module nạp được, giao diện và máy chủ khớp nhau."""
import importlib
import re
import unittest

from app import main

from . import REAL_ROOT
from .helpers import Case, make

STATIC = REAL_ROOT / "app" / "static"


def read(name):
    return (STATIC / name).read_text(encoding="utf-8")


class App(Case):
    def test_nap_moi_module(self):
        for f in sorted((REAL_ROOT / "app").glob("*.py")):
            with self.subTest(f.stem):
                importlib.import_module(f"app.{f.stem}")

    def test_id_trong_js_co_trong_html(self):
        """Nút / ô mà app.js gắn sự kiện lúc mở trang phải tồn tại, thiếu 1 cái là cả giao diện chết."""
        html, js = read("index.html"), read("app.js")
        ids = set(re.findall(r'\bid="([\w-]+)"', html))
        self.assertEqual(len(ids), len(re.findall(r'\bid="([\w-]+)"', html)), "index.html có id bị trùng")
        need = set(re.findall(r"^\$\('#([\w-]+)'\)\.", js, re.M))
        self.assertFalse(need - ids, "app.js dùng id không có trong index.html")

    def test_api_trong_js_co_tren_may_chu(self):
        paths = [r.path for r in main.app.routes]
        for r in list(main.app.routes):
            paths += [x.path for x in getattr(getattr(r, "original_router", None), "routes", [])]
        rx = [re.compile(re.sub(r"\{[^}]+\}", "[^/]+", p) + "$") for p in paths if p.startswith("/api/")]
        for u in set(re.findall(r"""api\(['"`](/api/[^'"`?]+)""", read("app.js"))):
            u = re.sub(r"\$\{[^}]*\}", "x", u)
            if u.endswith("/"):
                u += "x"            # '/api/stats/' + id
            with self.subTest(u):
                self.assertTrue(any(r.match(u) for r in rx), "máy chủ không có đường dẫn này")

    def test_buoc_hang_doi_co_ten_tren_giao_dien(self):
        from app.pipeline import SLOT, STEP_VI
        line = re.search(r"const STEP_VI = \{(.*?)\};", read("app.js"), re.S)[1]
        for step in SLOT:
            with self.subTest(step):
                self.assertIn(step, STEP_VI)
                self.assertRegex(line, rf"\b{step}:")

    def test_may_chu(self):
        try:
            from fastapi.testclient import TestClient
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest(f"thiếu thư viện thử máy chủ: {e}") from e
        c = TestClient(main.app)
        p = make(sec=6.0, output="render/a.mp4")
        for u in ("/", "/api/projects", f"/api/projects/{p['id']}", "/api/board", "/api/settings", "/api/stats", "/api/pause"):
            with self.subTest(u):
                self.assertEqual(c.get(u).status_code, 200)
        self.assertEqual(c.put(f"/api/stats/{p['id']}", json={"views": "1,2K"}).json()["views"], 1200)
        self.assertEqual(c.put(f"/api/stats/{p['id']}", json={"views": "abc"}).status_code, 400)
        self.assertEqual(c.put("/api/stats/khong-co", json={"views": "1"}).status_code, 400)
        self.assertEqual(c.get("/api/stats").json()["reports"]["ja"]["n"], 1)

    def test_run_bat_giu_CRLF(self):
        for f in [REAL_ROOT / x for x in ("run.bat", "kiem_tra.bat", "chuyen_folder.bat")]:
            with self.subTest(f.name):
                b = f.read_bytes()
                self.assertEqual(b.count(b"\n"), b.count(b"\r\n"), "file .bat phải xuống dòng kiểu Windows (CRLF)")
