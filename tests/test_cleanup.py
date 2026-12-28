"""🧹 Tự dọn: chỉ dọn đúng thứ thừa của video đã xuất, dọn xong vẫn xuất lại được."""
import os
import shutil
import subprocess
import sys
import time
import types
import unittest
from unittest import mock

from PIL import Image

from app import cleanup, jobs, pipeline, tts
from app import config as C
from app import highlight as HL
from app import project as P
from app.config import load_settings, save_settings

from . import REAL_FONTS
from .helpers import Case, log, make
from .test_layout import FakeModel

H = 3600


@unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
class Cleanup(Case):
    def setUp(self):
        super().setUp()
        cleanup._tried.clear()
        jobs._jobs.clear()

    def video(self, picked=False):
        """s01: ảnh · s02: clip từ video nguồn · s03: ảnh bạn upload."""
        p = make(3, chars=30, sec=5.0, voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}, bgm={"file": "", "volume": 0})
        b = P.pdir(p["id"])
        for s in ("s01", "s02", "s03"):
            (b / "media" / s).mkdir(parents=True, exist_ok=True)
        for n in ("s01/c1.jpg", "s01/c2.jpg", "s01/c9.jpg", "s01/cover_ab.jpg", "s02/v1.jpg", "s02/v2.jpg", "s02/v3.jpg",
                  "s03/u0123abcd.jpg", "s03/u9999abcd.jpg", "s03/goc.jpg"):
            Image.new("RGB", (1280, 720), (40, 90, 160)).save(b / "media" / n)
        for n, sec in (("aaaaaaaaaaaa.mp4", 30), ("bbbbbbbbbbbb.mp4", 5), ("upload_0123456789.mp4", 5)):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=30:d={sec}", "-c:v", "libx264",
                            "-preset", "ultrafast", str(b / "sources" / n)], check=True)
        (b / "sources" / "aaaaaaaaaaaa.ja.vtt").write_text("WEBVTT")
        (b / "render" / "x.mp4").write_bytes(b"0" * 5000)
        for n in ("video.mp4", "mix.wav"):
            (b / "render" / n).write_bytes(b"0" * 5000)
        img = lambda f, **k: {"kind": "image", "file": "media/" + f, **k}                                          # noqa: E731
        vid = lambda t, i: {"kind": "video", "file": "sources/aaaaaaaaaaaa.mp4", "start": t, "thumb": f"media/s02/v{i}.jpg"}  # noqa: E731

        def add(pp):
            a, v, u = pp["scenes"]
            a.update(items=[img("s01/c1.jpg", cropped_from="media/s01/c9.jpg")], picked=True,
                     candidates=[img("s01/c1.jpg", cropped_from="media/s01/c9.jpg"), img("s01/c2.jpg"), img("s01/cover_ab.jpg", src="cover-gemini")])
            v.update(kind="video", items=[vid(3.0, 1)], candidates=[vid(3.0, 1), vid(12.0, 2), vid(20.0, 3)], picked=picked)
            u.update(items=[img("s03/u0123abcd.jpg")], candidates=[img("s03/goc.jpg")])
            pp["output"] = "render/x.mp4"
            pp["checked"] = {"at": 0, "output": "render/x.mp4"}       # 👀 đã xem lại → được dọn
        P.update(p["id"], add)
        return p["id"], b

    def files(self, b):
        return {f.relative_to(b).as_posix() for d in ("media", "sources", "render") for f in (b / d).rglob("*") if f.is_file()}

    def test_don_dung_thu_thua(self):
        pid, b = self.video()
        self.assertGreater(cleanup.clean(pid, log), 100_000)
        left, p = self.files(b), P.load(pid)
        for f in ("media/s01/c1.jpg", "media/s01/c9.jpg", "media/s01/cover_ab.jpg", "media/s03/u0123abcd.jpg", "media/s03/u9999abcd.jpg",
                  "sources/upload_0123456789.mp4", "render/x.mp4"):
            self.assertIn(f, left)
        for f in ("media/s01/c2.jpg", "media/s03/goc.jpg", "media/s02/v3.jpg", "sources/aaaaaaaaaaaa.mp4", "sources/bbbbbbbbbbbb.mp4",
                  "sources/aaaaaaaaaaaa.ja.vtt", "render/video.mp4", "render/mix.wav"):
            self.assertNotIn(f, left)
        for s in p["scenes"]:
            for c in s["items"] + s["candidates"]:
                self.assertTrue((b / c["file"]).exists(), c["file"])              # giao diện không còn ô trỏ tới file đã xóa
        v = p["scenes"][1]
        self.assertEqual(len(v["candidates"]), 2)          # 5,6 giây / 2,5 giây → bước xuất dùng 2 đoạn
        self.assertEqual({c["start"] for c in v["candidates"]}, {0.0})
        self.assertGreaterEqual(HL.probe_duration(b / v["items"][0]["file"]), 6)
        before = self.files(b)
        self.assertLess(cleanup.clean(pid, log), 1000)     # dọn lần 2: không mất thêm gì
        self.assertEqual(self.files(b), before)

    def test_ban_da_chon_thi_chi_giu_doan_do(self):
        pid, b = self.video(picked=True)
        cleanup.clean(pid, log)
        self.assertEqual(len(P.load(pid)["scenes"][1]["candidates"]), 1)

    def test_cat_loi_thi_giu_nguon(self):
        pid, b = self.video()
        with mock.patch.object(cleanup, "_cut", return_value=False):
            cleanup.clean(pid, log)
        self.assertTrue((b / "sources/aaaaaaaaaaaa.mp4").exists())
        self.assertFalse((b / "sources/bbbbbbbbbbbb.mp4").exists())
        self.assertEqual(P.load(pid)["scenes"][1]["items"][0]["file"], "sources/aaaaaaaaaaaa.mp4")

    def age(self, pid, h):
        t = time.time() - h * H
        for f in ("project.json", "render/x.mp4"):
            os.utime(P.pdir(pid) / f, (t, t))

    def test_toi_han(self):
        pid = make(1)["id"]
        (P.pdir(pid) / "render" / "x.mp4").write_bytes(b"0")
        P.update(pid, lambda pp: pp.update(output="render/x.mp4"))
        save_settings({"clean_from": time.time() - 100 * H})
        self.age(pid, 25)
        self.assertEqual(cleanup.due(), [])                                    # 👀 chưa xem lại → không dọn
        P.update(pid, lambda pp: pp.update(checked={"at": time.time() - 99 * H, "output": "render/x.mp4"}))   # xem từ lâu
        for h, ok in ((23, False), (25, True)):
            self.age(pid, h)
            self.assertEqual(cleanup.due(), [pid] if ok else [], h)
        save_settings({"clean_hours": 0})
        self.assertEqual(cleanup.due(), [])
        save_settings({"clean_hours": 24, "clean_from": 0})                    # xuất trước khi có tính năng → không đụng
        self.assertEqual(cleanup.due(), [])
        self.assertGreater(load_settings()["clean_from"], 0)
        save_settings({"clean_old": True})
        self.assertEqual(cleanup.due(), [pid])
        os.utime(P.pdir(pid) / "project.json")                                 # vừa sửa → chờ thêm 24 giờ
        self.assertEqual(cleanup.due(), [])
        for ch in ({"output": ""}, {"output": "render/mat.mp4"}, {"output": "render/x.mp4", "auto": {"state": "queued"}}):
            P.update(pid, lambda pp: pp.update(ch))
            self.age(pid, 99)
            self.assertEqual(cleanup.due(), [], ch)

    def test_tu_chay_va_xuat_lai_duoc(self):
        """Hàng đợi tự dọn → sau đó đọc lại giọng, xuất lại: cảnh video vẫn có hình (không trống)."""
        from app import render
        for f in REAL_FONTS.glob("*.[ot]tf"):
            shutil.copy(f, C.FONTS / f.name)
        pid, b = self.video()
        self.age(pid, 30)
        save_settings({"clean_old": True})
        cleanup.tick()
        self.assertTrue(jobs.wait(pid, 30))
        self.assertEqual(jobs.get(pid)["status"], "done")
        self.assertFalse((b / "sources/aaaaaaaaaaaa.mp4").exists())
        self.assertEqual(cleanup.due(), [])
        self.assertNotIn("clean", pipeline.SLOT)
        msgs = []
        with mock.patch.object(tts, "get_model", lambda log: FakeModel()), \
                mock.patch.dict(sys.modules, {"omnivoice": types.SimpleNamespace(VoiceClonePrompt=mock.Mock())}):
            tts.synth(pid, log)
        render.render(pid, lambda m, p=None: msgs.append(m))
        self.assertFalse([m for m in msgs if "để trống" in m])
        self.assertGreater((b / P.load(pid)["output"]).stat().st_size, 20000)
        self.assertFalse({"render/video.mp4", "render/mix.wav", "render/narration.wav"} & self.files(b))


class SeenOnly(Case):
    """🧹 Chỉ dọn video đã 👀 xem lại (hoặc 📤 đã đăng); xuất lại sau khi xem (⚠️) → chờ xem lại."""

    def test_chi_don_video_da_xem(self):
        pid = make(1)["id"]
        (P.pdir(pid) / "render" / "x.mp4").write_bytes(b"0")
        P.update(pid, lambda pp: pp.update(output="render/x.mp4"))
        save_settings({"clean_hours": 24, "clean_old": True})
        old = time.time() - 30 * H

        def age():
            for f in ("project.json", "render/x.mp4"):
                os.utime(P.pdir(pid) / f, (old, old))
        age()
        self.assertEqual(cleanup.due(), [])
        P.set_checked(pid)                     # vừa bấm 👀 (video xuất từ 30 giờ trước) → dọn luôn, không chờ thêm 24 giờ
        os.utime(P.pdir(pid) / "render/x.mp4", (old, old))
        self.assertEqual(cleanup.due(), [pid])
        P.update(pid, lambda pp: pp.update(rendered_at=time.time()))       # ⚠️ xuất lại sau khi xem
        age()
        self.assertEqual(cleanup.due(), [])
        P.update(pid, lambda pp: pp.update(posted=True))                   # 📤 đã đăng = đã xem
        age()
        self.assertEqual(cleanup.due(), [pid])
