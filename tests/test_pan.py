"""🎥 Lia máy: ảnh ngang trên bố cục tràn màn → trượt ngang thay vì cắt mất 2 bên."""
import shutil
import subprocess
import unittest
from unittest import mock

from PIL import Image

from app import render as R
from app.config import FPS, H, W

from .helpers import Case


class Plan(Case):
    def img(self, w, h):
        f = self.tmp / f"i{w}x{h}.jpg"
        Image.new("RGB", (w, h), (30, 120, 60)).save(f)
        return f

    def setUp(self):
        super().setUp()
        from app import config as C
        self.tmp = C.ROOT / "pan_test"
        self.tmp.mkdir(exist_ok=True)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_chon_lia_hay_cat(self):
        wide = self.img(1920, 1080)
        with mock.patch("app.face.main_faces", return_value=[]):
            a, b = R.pan_plan(wide, 4.0)                              # cảnh rộng không có người → lia
            self.assertLess(a, b)
            self.assertEqual(R.pan_plan(wide, 4.0, flip=True), (b, a))   # đổi chiều xen kẽ
            self.assertIsNone(R.pan_plan(wide, 4.0, fit="fill"))         # bạn chọn cắt tràn
            self.assertIsNone(R.pan_plan(self.img(1080, 1350), 4.0))    # ảnh dọc → cắt như cũ
            self.assertIsNone(R.pan_plan(wide, 4.0, focus=[0.4, 0.1, 0.55, 0.9]))   # chỗ AI khoanh vừa 1 khung
            a, b = R.pan_plan(wide, 6.0, focus=[0.05, 0.1, 0.95, 0.9])
            self.assertLess(a, 0.3)
            self.assertGreater(b, 0.7)
        one = [(900, 200, 120, 120, 1.0)]
        with mock.patch("app.face.main_faces", return_value=one):
            self.assertIsNone(R.pan_plan(wide, 4.0))                   # 1 người → cắt vào mặt
            self.assertIsNotNone(R.pan_plan(wide, 4.0, fit="pan"))     # bạn chọn luôn lia
        two = [(150, 200, 120, 120, 1.0), (1600, 220, 110, 110, 1.0)]
        with mock.patch("app.face.main_faces", return_value=two):
            a, b = R.pan_plan(wide, 6.0)                               # 2 người xa nhau → lia từ người này sang người kia
            self.assertLess(a, 0.15)
            self.assertGreater(b, 0.85)

    def test_khong_lia_qua_nhanh(self):
        with mock.patch("app.face.main_faces", return_value=[]):
            a, b = R.pan_plan(self.img(3840, 1080), 1.0)
        room_px = (3840 - 1080 * W / H) * H / 1080                     # quãng lia (điểm ảnh khung 1080×1920)
        self.assertLessEqual((b - a) * room_px, R.PAN_SPEED * 1.0 + 1)

    def test_bo_cuc(self):
        from app import layouts
        self.assertTrue(R.is_full(layouts.geometry("tactics")))
        self.assertFalse(R.is_full(layouts.geometry("sports")))

    @unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
    def test_dung_doan_lia(self):
        from app import layouts
        src = self.tmp / "s.png"
        im = Image.new("RGB", (1920, 1080), "black")
        im.paste((255, 0, 0), (0, 0, 200, 1080))          # mép trái đỏ, mép phải xanh
        im.paste((0, 0, 255), (1720, 0, 1920, 1080))
        im.save(src)
        out = self.tmp / "o.mp4"
        R.pan_part(src, (0.0, 1.0), 2.0, out, layouts.geometry("tactics"), self.tmp / "p.jpg")
        n = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                "stream=nb_read_frames", "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout)
        self.assertEqual(n, round(2.0 * FPS))

        def px(t, x):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-f", "rawvideo",
                                  "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            i = (H // 2 * W + x) * 3
            return raw[i:i + 3]
        self.assertGreater(px(0.0, 20)[0], 150)                        # đầu: thấy mép trái (đỏ)
        self.assertGreater(px(1.95, W - 20)[2], 150)                   # cuối: thấy mép phải (xanh)


class Api(Case):
    def test_luu_lua_chon(self):
        from fastapi.testclient import TestClient

        from app.main import app
        from .helpers import make
        p = make(2, layout="tactics")
        sc = p["scenes"]
        sc[0]["fit"], sc[1]["fit"] = "pan", "lung tung"
        r = TestClient(app).put(f"/api/projects/{p['id']}", json={"scenes": sc}).json()
        self.assertEqual([s["fit"] for s in r["scenes"]], ["pan", ""])
