"""🏟️ Bố cục Sa bàn chiến thuật: chuẩn hóa sa bàn, các bước nối nhau, bóng, viết content, lưu, phụ đề, xuất video thật."""
import json
import shutil
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import config as C
from app import layouts, script_gen, tts
from app import project as P
from app import tactics as T
from app.config import save_settings

from . import REAL_FONTS
from .helpers import Case, log, make

FIELD = [{"id": x, "team": "B", "pos": x} for x in ("P", "C", "1B", "2B", "SS", "3B", "LF", "CF", "RF")] + \
        [{"id": "B", "team": "A", "pos": "B", "label": "打"}]
SHIFT = {"view": "full", "players": [{"id": "SS", "team": "B", "x": 58, "y": 46}], "focus": ["SS"],
         "zones": [{"x0": 50, "y0": 30, "x1": 75, "y1": 55, "color": "red", "label": "内野3人が右側"}]}
PLAY = {"view": "infield", "moves": [{"type": "pitch", "t": [0, 0.2]}, {"type": "hit", "from": "B", "to": [60, 46], "t": [0.25, 0.5]},
                                     {"type": "throw", "from": "SS", "to": "1B", "t": [0.6, 0.8]},
                                     {"type": "run", "who": "B", "to": "1B", "t": [0.3, 0.95]}]}


class BoardData(Case):
    def test_chuan_hoa(self):
        b = T.clean_board(json.dumps({"view": "nowhere", "players": [{"id": "SS", "pos": "ss", "team": "b"}, {"id": "Z"}],
                                      "moves": [{"type": "fly"}, {"type": "pass", "from": "A1", "to": [10, 500], "t": [0.5, 0.2]}],
                                      "zones": [{"x": 1}], "note": "x" * 50}), "baseball")
        self.assertEqual(b["players"], [{"id": "SS", "team": "B", "pos": "SS", "label": "SS"}])
        self.assertEqual(b["moves"], [{"type": "pass", "from": "A1", "to": [10, 110.0]}])   # t ngược → bỏ t, tọa độ bị kẹp
        self.assertNotIn("view", b)
        self.assertEqual(len(b["note"]), 30)
        self.assertIsNone(T.clean_board("{hỏng", "soccer"))
        self.assertIsNone(T.clean_board({}, "soccer"))

    def test_cac_buoc_noi_nhau_va_bong(self):
        sc = [{"board": T.clean_board({"view": "full", "players": FIELD, "ball": "P"}, "baseball")},
              {"id": "photo"},
              {"board": T.clean_board(SHIFT, "baseball")},
              {"board": T.clean_board(PLAY, "baseball")}]
        pl = T.plan(sc, "baseball")
        self.assertIsNone(pl[1])
        self.assertEqual(len(pl[2]["board"].players), 10)               # chỉ dời SS, 9 người còn lại giữ nguyên
        self.assertEqual(pl[3]["board"].pos("SS", 0), (58, 46))          # cảnh sau tiếp vị trí cuối của cảnh trước
        bd = pl[3]["board"]
        self.assertEqual(bd.ball(0.9)[2], "1B")                         # ném về gôn 1 → người gôn 1 giữ bóng
        self.assertGreater(bd.ball(0.4)[1], 0.5)                        # bóng đang bay cao (cú đánh)
        self.assertAlmostEqual(bd.pos("B", 1.0)[0], T.BASES["1B"][0], 3)
        self.assertEqual(pl[3]["cam0"], T.BASE_VIEWS["full"])           # camera đi từ khung cũ sang khung mới
        self.assertEqual(pl[3]["cam1"], T.BASE_VIEWS["infield"])

    def test_so_do_bong_da(self):
        b = T.Board(T.clean_board({"formation_a": "4-3-3", "formation_b": "4-4-2", "ball": "A6"}, "soccer"), {}, "soccer")
        self.assertEqual(len(b.players), 22)
        self.assertLess(b.players["A1"]["y"], 10)                       # thủ môn đội đỏ ở khung thành dưới
        self.assertGreater(b.players["B1"]["y"], 90)
        self.assertIsNone(T.clean_board({"formation_a": "4-4-4"}, "soccer"))   # sơ đồ sai (12 người)

    def test_ve_khung_hinh(self):
        for sport, boards in (("baseball", [{"view": "full", "players": FIELD, "ball": "P"}, PLAY]),
                              ("soccer", [{"view": "full", "formation_a": "4-3-3", "formation_b": "4-4-2", "ball": "B6"},
                                          {"view": "top", "moves": [{"type": "press", "who": "A9", "to": "B6"},
                                                                     {"type": "shot", "from": "B6", "to": "GOAL"}],
                                           "lines": [{"y": 72, "label": "line"}]}])):
            pl = T.plan([{"board": T.clean_board(b, sport)} for b in boards], sport)
            for it in pl:
                pa = T.Painter(it, 3.0, "タイトル", "ja", ("赤", "青"))
                for t in (0, 1.4, 2.9):
                    self.assertEqual(pa.frame(t).size, (1080, 1920))


class Writing(Case):
    def test_prompt_va_sa_ban(self):
        save_settings({"retention_edit": False, "fact_check": False})
        for sport, key in (("baseball", "本塁 (50,12)"), ("soccer", "formation_a")):
            data = {"title": "t", "screen": {"title": "シフト禁止の理由", "team_a": "攻撃", "team_b": "守備"}, "sources": [], "voice": {},
                    "scenes": [{"chunks": ["2023年、ある守り方が禁止された"], "tts": "a"},
                               {"chunks": ["普通の守備"], "tts": "b", "board": {"view": "full", "players": FIELD}},
                               {"chunks": ["賛成？反対？"], "tts": "c", "board": "{hỏng"}]}
            with self.subTest(sport), mock.patch.object(script_gen, "ask_writer", side_effect=[json.dumps(data, ensure_ascii=False)]) as a:
                p = make(0, layout="tactics", sport=sport, video_pct=60)
                script_gen.generate(p["id"], log)
                prompt = a.call_args_list[0].args[1]
                self.assertIn("戦術ボードで解説", prompt)
                self.assertIn(key, prompt)
                self.assertIn("二択", prompt)
                sc = P.load(p["id"])["scenes"]
                self.assertEqual(len(sc[1]["board"]["players"]), 10)
                self.assertEqual(sc[1]["kind"], "image")
                self.assertNotIn("board", sc[2])                       # sa bàn hỏng → ảnh toàn màn hình

    def test_luu_sa_ban_sua_tay(self):
        from app.main import app
        p = make(2, layout="tactics", sport="soccer")
        P.update(p["id"], lambda pp: pp["scenes"][0].update(board={"view": "full", "formation_a": "4-3-3"}))
        cl = TestClient(app)
        scenes = P.load(p["id"])["scenes"]
        scenes[0]["board"] = "{hỏng"                                    # gõ sai JSON → giữ sa bàn cũ
        scenes[1]["board"] = json.dumps({"view": "top", "formation_b": "4-4-2"})
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": scenes}).json()
        self.assertEqual(r["scenes"][0]["board"]["formation_a"], "4-3-3")
        self.assertEqual(r["scenes"][1]["board"], {"view": "top", "formation_b": "4-4-2"})
        scenes = r["scenes"]
        scenes[1]["board"] = ""
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": scenes}).json()
        self.assertNotIn("board", r["scenes"][1])

    def test_phu_de_duoi_sa_ban(self):
        p = make(3, chars=12, layout="tactics", sec=2.0)
        P.update(p["id"], lambda pp: pp["scenes"][1].update(board={"formation_a": "4-3-3"}))
        p = P.load(p["id"])
        out = C.ROOT / "t.ass"
        layouts.build_ass("tactics", p, p["scenes"], [0, 2, 4], 6.0, out)
        ass = out.read_text(encoding="utf-8")
        self.assertIn(f"\\pos(540,{T.SUB_Y})", ass)
        self.assertEqual(ass.count("\\alpha&H30&"), 2)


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
    def test_xuat_video_sa_ban(self):
        from PIL import Image

        from app import render
        for f in REAL_FONTS.glob("*.[ot]tf"):
            shutil.copy(f, C.FONTS / f.name)
        p = make(3, chars=10, layout="tactics", screen={"title": "シフト禁止", "team_a": "攻撃", "team_b": "守備"},
                 voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}, bgm={"file": "", "volume": 0})
        d = P.pdir(p["id"]) / "media"

        def add(pp):
            (d / "s01").mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (800, 1000), (40, 90, 160)).save(d / "s01" / "a.jpg")
            pp["scenes"][0]["items"] = [{"kind": "image", "file": "media/s01/a.jpg"}]
            pp["scenes"][1]["board"] = T.clean_board({"view": "full", "players": FIELD, "ball": "P"}, "baseball")
            pp["scenes"][2]["board"] = T.clean_board(PLAY, "baseball")
        P.update(p["id"], add)
        tts.synth(p["id"], log)
        msgs = []
        render.render(p["id"], lambda m, *a: msgs.append(m))
        out = P.pdir(p["id"]) / P.load(p["id"])["output"]
        self.assertGreater(out.stat().st_size, 20000)
        self.assertTrue(any("2 cảnh sa bàn" in m for m in msgs), msgs[:5])
