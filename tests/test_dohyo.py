"""⚪ Bố cục Võ đài sumo (土俵図解): chuẩn hóa dữ liệu, biên đạo theo kiểu thắng, không tìm ảnh cho cảnh võ đài,
viết content (không hỏi khán giả), lưu JSON sửa tay, phụ đề, xuất video thật."""
import json
import math
import shutil
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import config as C
from app import dohyo as D
from app import layouts, media, pipeline, script_gen, tts
from app import project as P
from app.config import save_settings

from . import REAL_FONTS
from .helpers import Case, log, make

SC = {"east": "翔の山", "west": "大海", "east_kg": "110kg", "west_kg": 175, "winner": "east", "kimarite": "下手投げ"}
THROW = [None, {"phase": "intro", "badge": {"label": "体重差", "value": "65kg", "note": "≈ 大人ひとり分"}},
         {"phase": "ifstraight"}, {"phase": "tachiai"}, {"phase": "dodge"}, {"phase": "grip"}, {"phase": "throw"},
         {"phase": "finish"}, {"phase": "summary"}]


def scenes_of(phases):
    return [{"bout": D.clean_bout(b)} if b else {} for b in phases]


class Data(Case):
    def test_chuan_hoa(self):
        self.assertEqual(D.clean_bout('{"phase": "grip", "grip": "uwate", "note": "' + "あ" * 30 + '"}'),
                         {"phase": "grip", "grip": "uwate", "note": "あ" * 16})
        self.assertIsNone(D.clean_bout({"phase": "fly"}))
        self.assertIsNone(D.clean_bout("{hỏng"))
        sc = D.clean_screen(dict(SC, winner="西", family="nope"))
        self.assertEqual((sc["east_kg"], sc["west_kg"], sc["winner"], sc["family"]), (110, 175, "west", ""))
        self.assertEqual(D.family(sc), "throw")
        self.assertEqual(D.family({"kimarite": "Yorikiri", "kimarite_ja": "寄り切り"}), "force")
        self.assertEqual(D.family({"kimarite": "x", "family": "slap"}), "slap")
        self.assertEqual(D.default_grip({"kimarite": "上手投げ"}), "uwate")

    def test_bien_dao_quang(self):
        pl = D.plan(scenes_of(THROW), SC)
        self.assertIsNone(pl[0])                                         # cảnh mở đầu = ảnh / video thật
        self.assertEqual([x["phase"] for x in pl[1:]], [b["phase"] for b in THROW[1:]])
        self.assertTrue(pl[6]["rot"])                                    # quăng = xoay quanh người thắng
        self.assertEqual(pl[6]["l1"]["fall"], 1.0)
        self.assertEqual(pl[5]["grip"], "shitate")                       # 下手投げ → nắm 下手
        for a, b in zip(pl[1:], pl[2:]):                                 # nối tiếp: cảnh sau bắt đầu ở chỗ cảnh trước dừng
            if not b["rot"]:
                self.assertEqual((a["w1"]["x"], a["l1"]["y"]), (b["w0"]["x"], b["l0"]["y"]))

    def test_bien_dao_ep_ra(self):
        sc = dict(SC, winner="west", kimarite="寄り切り")
        pl = D.plan(scenes_of([{"phase": "intro"}, {"phase": "tachiai"}, {"phase": "grip"}, {"phase": "drive"}, {"phase": "finish"}]), sc)
        end = pl[-1]["l1"]
        self.assertGreater(math.hypot(end["x"], end["y"]), D.RING)        # người thua ra khỏi vòng 俵
        self.assertFalse(end["fall"])
        self.assertEqual(pl[2]["grip"], "morozashi")

    def test_ve_moi_buoc(self):
        for fam, phases in (("throw", THROW), ("slap", [{"phase": "tachiai"}, {"phase": "slap"}, {"phase": "finish"}]),
                            ("push", [{"phase": "tachiai"}, {"phase": "drive", "note": "一気に"}, {"phase": "finish"}])):
            sc = scenes_of(phases)
            if fam == "throw":
                sc[-1]["summary"] = {"title": "3つ", "points": [{"label": "ななめ", "value": "正面で受けない"}]}
            for it in D.plan(sc, dict(SC, family=fam)):
                if it:
                    for lang in ("ja", "ko"):
                        pa = D.Painter(it, 3.0, "タイトル", lang)
                        for t in (0.1, 1.5, 2.9):
                            im = pa.frame(t)
                            self.assertEqual(im.size, (C.W, C.H))

    def test_khong_can_anh(self):
        s = {"id": "s01", "bout": {"phase": "intro"}}
        self.assertFalse(P.needs_media(s))
        self.assertTrue(P.needs_media({"id": "s02"}))
        p = make(3, layout="dohyo")
        P.update(p["id"], lambda pp: pp["scenes"][1].update(bout={"phase": "intro"}))
        self.assertEqual(pipeline.missing_media(P.load(p["id"])), ["s01", "s03"])
        calls = []
        def fake(pid, s, *a, **k):
            calls.append(s["id"])
            s["items"] = [{"kind": "image", "file": "x.jpg"}]
        with mock.patch.object(media, "fill_images", fake), \
                mock.patch("app.cover.money_cover", lambda *a: None):
            media.fill_all(p["id"], log)
        self.assertEqual(calls, ["s01", "s03"])

    def test_phu_de(self):
        p = make(3, chars=12, layout="dohyo", sec=2.0)
        out = C.ROOT / "d.ass"
        layouts.build_ass("dohyo", p, p["scenes"], [0, 2, 4], 6.0, out)
        self.assertIn(f"\\pos(540,{D.SUB_Y})", out.read_text(encoding="utf-8"))


class Writing(Case):
    def test_prompt_va_chuan_hoa(self):
        save_settings({"retention_edit": False, "fact_check": False})
        data = {"title": "t", "sources": [], "voice": {}, "screen": dict(SC, title="体重差65kg"), "scenes": [
            {"chunks": ["65kgも軽いほうが"], "tts": "a", "video_query": "炎鵬 下手投げ"},
            {"chunks": ["東は110kg"], "tts": "b", "image_query": "q", "bout": {"phase": "intro"}},
            {"chunks": ["まわしの内側"], "tts": "c", "image_query": "q", "bout": '{"phase": "grip", "grip": "shitate"}'},
            {"chunks": ["相手の勢いで"], "tts": "d", "image_query": "q", "bout": {"phase": "nope"}},
            {"chunks": ["まとめ"], "tts": "e", "image_query": "q",
             "summary": {"title": "3つ", "points": [{"label": "ななめ", "value": "正面で受けない"}]}}]}
        with mock.patch.object(script_gen, "ask_writer", side_effect=[json.dumps(data, ensure_ascii=False)]) as a:
            p = make(0, layout="dohyo", sport="sumo", video_pct=0)
            script_gen.generate(p["id"], log)
        prompt = a.call_args_list[0].args[1]
        self.assertIn("土俵図解", prompt)
        self.assertIn("screen.kimarite_ja", prompt)
        self.assertIn("問いかけ・コメントのお願い", prompt)
        p = P.load(p["id"])
        sc = p["scenes"]
        self.assertEqual([(s.get("bout") or {}).get("phase") for s in sc], [None, "intro", "grip", None, "summary"])
        self.assertEqual([s["kind"] for s in sc[1:3]], ["image", "image"])
        self.assertEqual(p["screen"]["west_kg"], 175)
        self.assertEqual(p["screen"]["east_kg"], 110)

    def test_luu_json_sua_tay(self):
        from app.main import app
        p = make(2, layout="dohyo")
        cl = TestClient(app)
        sc = P.load(p["id"])["scenes"]
        sc[0]["bout"] = '{"phase": "throw", "note": "回す"}'
        sc[1]["bout"] = "{hỏng"
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": sc}).json()
        self.assertEqual(r["scenes"][0]["bout"], {"phase": "throw", "note": "回す"})
        self.assertNotIn("bout", r["scenes"][1])
        sc = r["scenes"]
        sc[0]["bout"] = "{hỏng"                                          # JSON gõ sai → giữ bản cũ
        sc[1]["bout"] = ""
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": sc}).json()
        self.assertEqual(r["scenes"][0]["bout"]["phase"], "throw")

    def test_goi_y_y_tuong(self):
        from app import extras
        got = [{"title": "体重差65kg", "subject": "A", "sport": "other", "genre": "biography"}]
        with mock.patch.object(extras, "used_material", return_value=([], [])), \
                mock.patch.object(extras, "told_stories", return_value=[]), \
                mock.patch.object(extras, "ask", return_value=json.dumps(got, ensure_ascii=False)) as a:
            r = extras.suggest_ideas("ja", "", layout="dohyo")
        self.assertIn("土俵図解", a.call_args.args[0])
        self.assertEqual((r[0]["layout"], r[0]["sport"], r[0]["genre"]), ("dohyo", "sumo", "sports"))


@unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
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

    def test_xuat_video(self):
        from PIL import Image

        from app import render
        for f in REAL_FONTS.glob("*.[ot]tf"):
            shutil.copy(f, C.FONTS / f.name)
        p = make(4, chars=10, layout="dohyo", sport="sumo", screen=dict(SC, title="体重差65kg"),
                 voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}, bgm={"file": "", "volume": 0})
        base = P.pdir(p["id"])
        (base / "media" / "s01").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1200, 800), (160, 120, 80)).save(base / "media" / "s01" / "a.jpg")

        def add(pp):
            pp["scenes"][0]["items"] = [{"kind": "image", "file": "media/s01/a.jpg"}]
            for s, ph in zip(pp["scenes"][1:], ("tachiai", "grip", "finish")):
                s["bout"] = {"phase": ph}
        P.update(p["id"], add)
        tts.synth(p["id"], log)
        msgs = []
        render.render(p["id"], lambda m, *a: msgs.append(m))
        out = base / P.load(p["id"])["output"]
        self.assertGreater(out.stat().st_size, 20000)
        self.assertTrue(any("⚪ Võ đài sumo: 3 cảnh" in m for m in msgs), msgs[:8])
