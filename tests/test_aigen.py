"""🤖 Ảnh / video AI cho cảnh không có ảnh thật (Antigravity giả)."""
import re
import subprocess
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from app import aigen, claude_cli, cover, image_sources, layouts, marks, media, pipeline
from app import project as P
from app.config import ffmpeg_bin, save_settings

from .helpers import Case, make


class Gen(Case):
    def setUp(self):
        super().setUp()
        aigen._no_video_until = 0
        self.calls, self.logs = [], []
        save_settings({"ai_media": "both"})

    def log(self, msg, progress=None):
        self.logs.append(msg)

    def agy(self, image=True, video=True, home=None):
        def run(prompt, work, timeout=0):
            name = re.search(r"scene_\w+\.(png|mp4)", prompt)[0]
            self.calls.append((name[-3:], prompt))
            f = (home or work) / name
            if name.endswith("png") and image:
                Image.fromarray(np.random.randint(0, 255, (720, 1280, 3), "uint8")).save(f)
            elif name.endswith("mp4") and video:
                subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=640x360:d=3", str(f)], check=True)
            else:
                return '{"ok": false, "no_tool": true}'
            return '{"ok": true}'
        return mock.patch.object(claude_cli, "run_agy", side_effect=run)

    def scenes(self, pid):
        return P.load(pid)["scenes"]

    def test_tu_dong_khi_thieu(self):
        p = make(8, sec=3.0)
        P.update(p["id"], lambda pp: [s.update(kind="video") for s in pp["scenes"][:3]])
        with self.agy():
            left = aigen.fill_missing(p["id"], [s["id"] for s in p["scenes"]], self.log)
        kinds = [s["items"][0]["kind"] if s.get("items") else "" for s in self.scenes(p["id"])]
        self.assertEqual(kinds, ["video", "video"] + ["image"] * 4 + ["", ""])         # tối đa 2 video + 4 ảnh
        self.assertEqual(left, ["s07", "s08"])
        for s in self.scenes(p["id"])[:6]:
            self.assertTrue((P.pdir(p["id"]) / s["items"][0]["file"]).exists())
            self.assertFalse(list((P.pdir(p["id"]) / "media" / s["id"]).glob("_ai_*")))
        self.assertIn("NEVER depict a real", self.calls[0][1])

    def test_khong_co_cong_cu_video(self):
        p = make(3, sec=3.0)
        P.update(p["id"], lambda pp: [s.update(kind="video") for s in pp["scenes"]])
        with self.agy(video=False):
            self.assertEqual(aigen.fill_missing(p["id"], ["s01", "s02", "s03"], self.log), [])
        self.assertEqual([c[0] for c in self.calls], ["mp4", "png", "png", "png"])      # chỉ thử video 1 lần

    def test_mac_dinh_chi_tao_anh(self):
        save_settings({"ai_media": ""})
        p = make(1, sec=3.0)
        P.update(p["id"], lambda pp: pp["scenes"][0].update(kind="video"))
        with self.agy():
            self.assertEqual(aigen.fill_missing(p["id"], ["s01"], self.log), [])
        self.assertEqual([c[0] for c in self.calls], ["png"])

    def test_anh_khoe_tien_nam_trong_thu_muc_agy(self):
        d = P.pdir(make(1)["id"])
        box = d / "home" / ".gemini" / "brain"
        box.mkdir(parents=True)
        Image.new("RGB", (900, 600)).save(d / "src.jpg")

        def run(prompt, work, timeout=0):
            Image.new("RGB", (900, 600), "red").save(box / f"{re.search(r'cover_[0-9a-f]{8}', prompt)[0]}_123.png")
            return "ok"
        with mock.patch.object(Path, "home", return_value=d / "home"), mock.patch.object(claude_cli, "run_agy", side_effect=run):
            self.assertTrue(cover._agy(d / "src.jpg", d / "out.jpg", "yen", self.log))
        self.assertGreater(Image.open(d / "out.jpg").getpixel((5, 5))[0], 200)

    def test_loi_thi_dung(self):
        p = make(5, sec=3.0)
        with self.agy(image=False):
            self.assertEqual(len(aigen.fill_missing(p["id"], [s["id"] for s in p["scenes"]], self.log)), 5)
        self.assertEqual(len(self.calls), 2)

    def test_tat_va_tin_tuc(self):
        with self.agy():
            for kw, st in (({"genre": "news"}, "both"), ({}, "off")):
                save_settings({"ai_media": st})
                p = make(1, **kw)
                self.assertEqual(aigen.fill_missing(p["id"], ["s01"], self.log), ["s01"])
        self.assertEqual(self.calls, [])

    def test_file_nam_trong_thu_muc_cua_agy(self):
        home = P.pdir(make(1)["id"]) / "home"
        (home / ".gemini" / "x").mkdir(parents=True)
        Image.new("RGB", (900, 600)).save(home / ".gemini" / "x" / "khac.png")             # ảnh của lượt khác → không lấy
        p = make(1, title="b")
        with mock.patch.object(Path, "home", return_value=home), self.agy(home=home / ".gemini" / "x"):
            self.assertEqual(aigen.fill_missing(p["id"], ["s01"], self.log), [])

    def test_bam_nut(self):
        p = make(2, sec=3.0, images=True)
        with self.agy():
            aigen.run_scene(p["id"], self.log, "s02", "video", "sân vận động lúc hoàng hôn")
        s = self.scenes(p["id"])[1]
        self.assertEqual((s["kind"], s["items"][0]["kind"], s["picked"], len(s["candidates"])), ("video", "video", True, 1))
        self.assertIn("sân vận động lúc hoàng hôn", self.calls[0][1])
        self.assertEqual(self.scenes(p["id"])[0]["items"][0]["file"], "x.jpg")

    def test_noi_vao_buoc_tim_anh(self):
        p = make(3, sec=3.0)

        def fill(pid, s, used, log, **k):
            if s["id"] == "s02":
                raise RuntimeError("hết nguồn")
            s["items"] = [{"kind": "image", "file": "x.jpg"}]
        with self.agy(), mock.patch.object(media, "fill_images", side_effect=fill), mock.patch.object(image_sources, "wait_available"), \
                mock.patch.object(marks, "locate_marks"):
            media.fill_all(p["id"], self.log)
        self.assertEqual(pipeline.missing_media(P.load(p["id"])), [])
        self.assertTrue(aigen.is_ai(self.scenes(p["id"])[1]["items"][0]))
        self.assertNotIn("media_error", self.scenes(p["id"])[1])
        self.assertEqual(len(self.calls), 1)
        self.assertFalse([m for m in self.logs if "lỗi" in m or "Vẫn thiếu" in m], self.logs)

    def test_nhan_dung_canh(self):
        for name in layouts.BUILDERS:
            for lang, lab in aigen.LABEL.items():
                p = make(3, sec=3.0, lang=lang, images=True, screen={"title1": "a", "title2": "b", "title3": "c"})
                p["scenes"][1]["items"] = [{"kind": "video", "file": "v.mp4", "start": 0, "src": "ai-antigravity"}]
                out = P.pdir(p["id"]) / "t.ass"
                layouts.build_ass(name, p, p["scenes"], [0, 3, 6], 9.0, out)
                rows = [r for r in out.read_text(encoding="utf-8").splitlines() if lab in r]
                with self.subTest(name=name, lang=lang):
                    self.assertEqual(len(rows), 1)
                    self.assertIn("0:00:03.00,0:00:06.00", rows[0])
