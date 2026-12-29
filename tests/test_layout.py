"""🎨 Bố cục, nhãn ảnh AI, 🎙️ đọc giọng (model giả) và 🎬 xuất thử 1 video ngắn."""
import re
import shutil
import sys
import types
import unittest
from unittest import mock

import numpy as np

from app import config as C
from app import cover, layouts, tts
from app.config import save_settings
from app import project as P

from . import REAL_FONTS
from .helpers import Case, log, make


def ass(name, src="cover-gemini", lang="ja"):
    p = make(3, sec=3.0, lang=lang, screen={"title1": "山田", "title2": "年俸", "title3": "拒否"})
    p["scenes"][0].update(cover={"text": "年俸40億円"}, items=[{"kind": "image", "file": "x.jpg", "src": src}])
    out = P.pdir(p["id"]) / "t.ass"
    layouts.build_ass(name, p, p["scenes"], [0, 3, 6], 9.0, out)
    return out.read_text(encoding="utf-8")


class Layout(Case):
    def test_nhan_AI_sua_mac_dinh_tat(self):
        """🏷️ Ảnh mở đầu AI sửa: mặc định không còn nhãn “※AI加工イメージ”; bật lại trong Cài đặt thì có."""
        for lang in ("ja", "de"):
            self.assertNotIn(cover.AI_LABEL[lang], ass("general", lang=lang))
        save_settings({"ai_edit_label": True})
        self.assertIn(cover.AI_LABEL["ja"], ass("general"))

    def test_nhan_AI_co_o_moi_bo_cuc(self):
        save_settings({"ai_edit_label": True})                  # bạn bật nhãn trong Cài đặt
        for name in layouts.BUILDERS:
            for lang in ("ja", "ko", "de"):
                with self.subTest(name=name, lang=lang):
                    row = next((r for r in ass(name, lang=lang).splitlines() if cover.AI_LABEL[lang] in r), "")
                    self.assertTrue(row, "thiếu nhãn ảnh AI")
                    self.assertRegex(row, r"Dialogue: \d+,0:00:00\.00,0:00:03\.00")
                    y = int(float(re.search(r"\\pos\([\d.]+,([\d.]+)\)", row)[1]))
                    self.assertTrue(150 <= y <= 1440, f"nhãn nằm ở y={y}, TikTok che mất")
                    self.assertNotIn(cover.AI_LABEL[lang], ass(name, "bing", lang))        # ảnh thật → không gắn nhãn

    def test_chu_to(self):
        self.assertNotIn("年俸40億円", ass("general"))          # mặc định: không chữ vàng, không nhãn năm đỏ
        sc, g = [{"era": "2026年12月", "cover": {"text": "年俸40億円"}}], {"x": 0, "y": 400, "w": 1080, "h": 608}
        draw = lambda: "".join(layouts.era_rows(sc, [0], 3, g) + layouts.cover_rows(sc, [0], 3, g))     # noqa: E731
        save_settings({"cover_text": True})                     # cài đặt cũ còn lưu trên máy → vẫn không hiện
        self.assertEqual(draw(), "")
        save_settings({"cover_labels": True})
        self.assertIn("年俸40億円", ass("general"))
        self.assertTrue("2026年12月" in draw() and "年俸40億円" in draw())
        self.assertNotIn("年俸40億円", ass("fullscreen"))        # đã có tiêu đề 3 dòng


class FakeModel:
    def generate(self, text, speed=1.0, **kw):
        t = np.arange(int(tts.SR * max(1.0, len(text) / 6.5) / speed)) / tts.SR
        return [(0.3 * np.sin(2 * np.pi * 180 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 4 * t))).astype(np.float32)]

    def create_voice_clone_prompt(self, **kw):
        return mock.Mock()

    load_asr_model = lambda self: None  # noqa: E731


class Voice(Case):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(tts, "get_model", lambda log: FakeModel()),
                  mock.patch.dict(sys.modules, {"omnivoice": types.SimpleNamespace(VoiceClonePrompt=mock.Mock())})):
            p.start()
            self.addCleanup(p.stop)

    def test_doc_lai_xong_thi_het_can_doc_lai(self):
        p = make(3, voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False})
        tts.synth(p["id"], log)
        P.update(p["id"], lambda pp: pp["scenes"][1].update(tts="新しいセリフを読み直します", audio_stale=True))
        tts.synth(p["id"], log, only=["s02"])
        s = P.load(p["id"])["scenes"][1]
        self.assertNotIn("audio_stale", s)
        self.assertEqual(s["audio_text"], "新しいセリフを読み直します")

    @unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
    def test_xuat_video_that(self):
        from PIL import Image

        from app import render
        for f in REAL_FONTS.glob("*.[ot]tf"):
            shutil.copy(f, C.FONTS / f.name)
        for bg in ("sports", "fullscreen"):
            with self.subTest(bg):
                p = make(3, chars=16, layout=bg, voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False},
                         bgm={"file": "", "volume": 0})
                d = P.pdir(p["id"]) / "media"

                def add(pp):
                    for i, s in enumerate(pp["scenes"]):
                        (d / s["id"]).mkdir(parents=True, exist_ok=True)
                        Image.new("RGB", (1280, 720), (40 + 60 * i, 90, 160)).save(d / s["id"] / "a.jpg")
                        s["items"] = [{"kind": "image", "file": f"media/{s['id']}/a.jpg", "src": "cover-gemini" if not i else "bing"}]
                    pp["scenes"][0]["cover"] = {"text": "年俸40億円"}
                P.update(p["id"], add)
                tts.synth(p["id"], log)
                render.render(p["id"], log)
                out = P.pdir(p["id"]) / P.load(p["id"])["output"]
                self.assertGreater(out.stat().st_size, 20000)
