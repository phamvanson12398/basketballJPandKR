"""🗺️ Bố cục Bản đồ hành trình: kế hoạch camera / km, viết content có địa điểm, phụ đề, xuất video thật."""
import json
import shutil
import unittest
from unittest import mock

from app import config as C
from app import journey as J
from app import layouts, script_gen, tts
from app import project as P
from app.config import save_settings

from . import REAL_FONTS
from .helpers import Case, log, make

HOME = {"map_place": "花巻", "map_lat": 39.39, "map_lon": 141.12, "map_info": "15歳・高校へ/寮生活"}
SAPPORO = {"map_place": "札幌", "map_lat": 43.06, "map_lon": 141.35, "map_info": "18歳・プロ入り"}
LA = {"map_place": "ロサンゼルス", "map_lat": 34.07, "map_lon": -118.24, "map_info": "年俸100億円"}


class Plan(Case):
    def test_cac_chang_va_km(self):
        sc = [{"id": "s01"}, dict(HOME), dict(SAPPORO), {"id": "s04"}, dict(LA), dict(LA, map_info="2度目"), {"map_all": True}]
        pl = J.plan(sc)
        self.assertEqual([x and x["kind"] for x in pl], [None, "start", "move", None, "move", "hold", "all"])
        self.assertAlmostEqual(pl[2]["km1"], J.km_between((141.12, 39.39), (141.35, 43.06)), 3)
        self.assertGreater(pl[4]["stop"]["x"], 180)           # Nhật → Mỹ đi qua Thái Bình Dương (đường ngắn nhất)
        self.assertTrue(8500 < pl[-1]["total"] < 8800)      # 409 + 8245 km
        self.assertEqual(pl[-1]["flags1"], ["JP", "US"])
        self.assertEqual(len(pl[-1]["stops"]), 3)             # điểm "hold" không thêm điểm mới

    def test_nuoc_cua_diem(self):
        self.assertEqual(J.country_at(141.12, 39.39), "JP")
        self.assertEqual(J.country_at(127.73, 37.88), "KR")
        self.assertEqual(J.country_at(-0.07, 51.6), "GB")
        self.assertEqual(J.country_at(-150, 30), "")          # giữa Thái Bình Dương

    def test_toa_do_sai_thanh_anh_thuong(self):
        s = J.clean_scene({"map_place": "どこか", "map_lat": "abc", "map_lon": 10})
        self.assertNotIn("map_place", s)
        s = J.clean_scene({"map_place": " 札幌 ", "map_lat": "43.06", "map_lon": "141.35"})
        self.assertEqual((s["map_place"], s["map_lat"]), ("札幌", 43.06))
        self.assertEqual(J.clean_scene({"map_all": "true", "map_place": "x"}), {"map_all": True})
        self.assertEqual(J.plan([{"map_all": True}]), [None])  # chưa có điểm nào → ảnh thường

    def test_ve_khung_hinh(self):
        with mock.patch.object(J, "flag_image", return_value=None):
            pl = J.plan([dict(HOME), dict(LA), {"map_all": True}])
            for it in pl:
                pa = J.Painter(it, 3.0, "選手Aの道のり", "ja")
                for t in (0, 1.5, 2.9):
                    im = pa.frame(t)
                    self.assertEqual(im.size, (1080, 1920))


class Writing(Case):
    def test_prompt_va_truong_dia_diem(self):
        save_settings({"retention_edit": False, "fact_check": False})
        data = {"title": "t", "screen": {"title": "大谷翔平の道のり"}, "sources": [], "voice": {},
                "scenes": [{"chunks": ["人口3万の町から年俸100億円へ"], "tts": "a"},
                           {"chunks": ["花巻"], "tts": "b", **HOME},
                           {"chunks": ["ロス"], "tts": "c", **dict(LA, map_lat="34.07")},
                           {"chunks": ["一望"], "tts": "d", "map_all": True, "map_place": "x"}]}
        p = make(0, layout="journey", sport="baseball", video_pct=60)
        with mock.patch.object(script_gen, "ask_writer", side_effect=[json.dumps(data, ensure_ascii=False)]) as a:
            script_gen.generate(p["id"], log)
        prompt = a.call_args_list[0].args[1]
        self.assertIn("地図で追う人生の旅路", prompt)
        self.assertIn("map_lat", prompt)
        sc = P.load(p["id"])["scenes"]
        self.assertEqual(sc[2]["map_lat"], 34.07)
        self.assertEqual(sc[3], {**sc[3], "map_all": True})
        self.assertNotIn("map_place", sc[3])
        self.assertEqual([s["kind"] for s in sc[1:]], ["image"] * 3)     # cảnh bản đồ chỉ cần ảnh
        self.assertEqual(P.load(p["id"])["screen"]["title"], "大谷翔平の道のり")

    def test_phu_de_duoi_ban_do(self):
        p = make(3, chars=12, layout="journey", sec=2.0)
        P.update(p["id"], lambda pp: pp["scenes"][1].update(HOME))
        p = P.load(p["id"])
        out = C.ROOT / "j.ass"
        layouts.build_ass("journey", p, p["scenes"], [0, 2, 4], 6.0, out)
        ass = out.read_text(encoding="utf-8")
        self.assertIn(f"\\pos(540,{J.SUB_Y})", ass)
        self.assertEqual(ass.count("\\alpha&H30&"), 2)          # chớp trắng chỉ khi đổi ảnh ↔ bản đồ


class Render(Case):
    def setUp(self):
        super().setUp()
        import sys
        import types

        from .test_layout import FakeModel
        for x in (mock.patch.object(tts, "get_model", lambda log: FakeModel()),
                  mock.patch.dict(sys.modules, {"omnivoice": types.SimpleNamespace(VoiceClonePrompt=mock.Mock())})):
            x.start()
            self.addCleanup(x.stop)

    @unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
    def test_xuat_video_ban_do(self):
        from PIL import Image

        from app import render
        for f in REAL_FONTS.glob("*.[ot]tf"):
            shutil.copy(f, C.FONTS / f.name)
        p = make(4, chars=10, layout="journey", screen={"title": "選手Aの道のり"},
                 voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}, bgm={"file": "", "volume": 0})
        d = P.pdir(p["id"]) / "media"

        def add(pp):
            for i, s in enumerate(pp["scenes"]):
                (d / s["id"]).mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (800, 1000), (40 + 50 * i, 90, 160)).save(d / s["id"] / "a.jpg")
                s["items"] = [{"kind": "image", "file": f"media/{s['id']}/a.jpg"}]
            pp["scenes"][1].update(HOME)
            pp["scenes"][2].update(LA)
            pp["scenes"][3]["map_all"] = True
        P.update(p["id"], add)
        tts.synth(p["id"], log)
        msgs = []
        with mock.patch.object(J, "flag_image", return_value=None):
            render.render(p["id"], lambda m, *a: msgs.append(m))
        out = P.pdir(p["id"]) / P.load(p["id"])["output"]
        self.assertGreater(out.stat().st_size, 20000)
        self.assertTrue(any("3 cảnh bản đồ" in m for m in msgs), msgs[:5])
