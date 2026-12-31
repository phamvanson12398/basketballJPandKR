"""🔍 Bố cục Dừng hình phân tích: chuẩn hóa dữ liệu, AI xem ảnh chọn lúc dừng + chỗ vẽ, cùng pha bóng dùng chung video,
viết content (không hỏi khán giả), lưu / kéo chỉnh chỗ vẽ, phụ đề, xuất video thật."""
import json
import shutil
import subprocess
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import analysis as A
from app import config as C
from app import layouts, media, script_gen, tts
from app import project as P
from app import vision as VIS
from app.config import save_settings

from . import REAL_FONTS
from .helpers import Case, log, make

FZ = {"moment": "1塁走者がリードを取っている", "zoom": True,
      "marks": [{"type": "ring", "target": "1塁走者", "label": "주자"},
                {"type": "line", "target": "1塁ベース", "to": "1塁走者", "label": "3.8m"},
                {"type": "fly", "target": "x"}, {"type": "arrow", "target": "捕手"}],
      "badge": {"label": "리드 폭", "value": "3.8m", "note": "≈ 승용차 1대"}}
AI = {"frame": 2, "why": "走者がリード", "marks": [{"i": 1, "found": True, "x": 0.6, "y": 0.4, "r": 0.08},
                                                {"i": 2, "found": True, "x0": 0.7, "y0": 0.5, "x1": 0.6, "y1": 0.42}]}


def test_video(path, sec=10):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=640x360:rate=30:duration={sec}",
                    "-pix_fmt", "yuv420p", str(path)], check=True)


class Data(Case):
    def test_chuan_hoa(self):
        f = A.clean_freeze(json.dumps(FZ, ensure_ascii=False))
        self.assertEqual([m["type"] for m in f["marks"]], ["ring", "line"])   # loại sai kiểu + arrow thiếu điểm cuối
        self.assertEqual(f["marks"][1]["color"], "cyan")
        self.assertTrue(f["zoom"])
        self.assertEqual(f["badge"]["value"], "3.8m")
        self.assertIsNone(A.clean_freeze("{hỏng"))
        self.assertIsNone(A.clean_summary({"title": "x", "points": []}))
        sm = A.clean_summary({"title": "이 도루를 만든 3가지", "points": [{"label": "리드 폭", "value": "3.8m"}] * 5})
        self.assertEqual(len(sm["points"]), 3)

    def test_doc_cho_ve(self):
        m = A.parse_marks(AI, A.clean_freeze(FZ)["marks"])
        self.assertEqual((m[0]["x"], m[0]["r"]), (0.6, 0.08))
        self.assertEqual((m[1]["x0"], m[1]["y1"]), (0.7, 0.42))
        self.assertTrue(all(x["found"] for x in m))
        self.assertFalse(A.parse_marks({}, A.clean_freeze(FZ)["marks"])[0]["found"])

    def test_dem_so(self):
        self.assertEqual(A._count("3.8m", 0.5), "1.9m")
        self.assertEqual(A._count("1,3 s", 1.0), "1,3 s")
        self.assertEqual(A._count("0.04초", 0.5), "0.02초")
        self.assertEqual(A._count("빠름", 0.3), "빠름")


@unittest.skipUnless(shutil.which("ffmpeg"), "máy này không có ffmpeg")
class Locate(Case):
    def _proj(self, **kw):
        p = make(3, chars=10, layout="analysis", **kw)
        src = P.pdir(p["id"]) / "sources"
        src.mkdir(parents=True, exist_ok=True)
        test_video(src / "v.mp4")
        it = {"kind": "video", "file": "sources/v.mp4", "start": 1.0}

        def add(pp):
            pp["scenes"][0]["items"] = [dict(it)]
            pp["scenes"][1].update(items=[dict(it)], freeze=A.clean_freeze(FZ))
            pp["scenes"][2].update(items=[dict(it)], slow=True)
        return P.update(p["id"], add)

    def test_ai_chon_luc_dung_va_cho_ve(self):
        p = self._proj()
        with mock.patch.object(VIS, "provider", lambda: "antigravity"), \
                mock.patch.object(VIS, "ask_json", return_value=AI) as ask:
            self.assertEqual(A.locate(p["id"], log), 1)
            imgs = ask.call_args.args[1]
            self.assertEqual(len(imgs), 6)                                   # 6 khung hình để chọn lúc dừng
            self.assertIn("1塁ベース", ask.call_args.args[0])
            s = P.load(p["id"])["scenes"][1]
            self.assertTrue(A.pos_ok(s))
            self.assertAlmostEqual(s["freeze_pos"]["t"], A._times(P.pdir(p["id"]) / "sources/v.mp4", s["items"][0])[1])
            self.assertEqual(A.locate(p["id"], log), 0)                      # đã có, chưa đổi gì → không hỏi lại
            P.update(p["id"], lambda pp: pp["scenes"][1]["items"][0].update(start=3.0))
            self.assertFalse(A.pos_ok(P.load(p["id"])["scenes"][1]))           # đổi đoạn video → tìm lại
            self.assertEqual(A.locate(p["id"], log), 1)

    def test_tat_ai_xem_anh(self):
        p = self._proj()
        with mock.patch.object(VIS, "provider", lambda: "off"):
            A.locate(p["id"], log)
        fp = P.load(p["id"])["scenes"][1]["freeze_pos"]
        self.assertFalse(any(m["found"] for m in fp["marks"]))               # không vẽ gì, bạn tự đặt sau
        self.assertTrue(A.editor_frame(p["id"], "s02").exists())

    def test_cung_pha_bong_dung_chung_video(self):
        p = make(3, chars=10, layout="analysis")

        def add(pp):
            for s in pp["scenes"]:
                s.update(kind="video", play="A", video_query="q")
            pp["scenes"][2]["play"] = "B"
        P.update(p["id"], add)
        calls = []

        def fake_fill(pid, s, *a, **k):
            calls.append(s["id"])
            s["items"] = [{"kind": "video", "file": f"sources/{s['id']}.mp4", "start": 2.0}]
        with mock.patch.object(media, "fill_video", fake_fill), mock.patch.object(A, "locate", return_value=0), \
                mock.patch("app.cover.money_cover", lambda *a: None):
            media.fill_all(p["id"], log)
        sc = P.load(p["id"])["scenes"]
        self.assertEqual(calls, ["s01", "s03"])                              # s02 cùng pha A → không tìm video mới
        self.assertEqual(sc[1]["items"][0]["file"], "sources/s01.mp4")


class Writing(Case):
    def test_prompt_khong_hoi_khan_gia(self):
        save_settings({"retention_edit": False, "fact_check": False})
        data = {"title": "t", "sources": [], "voice": {}, "scenes": [
            {"chunks": ["이게 세이프라고?"], "tts": "a", "video_query": "q", "play": "A"},
            {"chunks": ["자, 여기서 멈춰봐"], "tts": "b", "video_query": "q", "play": "A", "freeze": FZ},
            {"chunks": ["아주 느리게 볼게"], "tts": "c", "video_query": "q", "play": "A", "slow": True},
            {"chunks": ["결국 출발 전에 갈렸어"], "tts": "d", "image_query": "q",
             "summary": {"title": "3가지", "points": [{"label": "리드 폭", "value": "3.8m"}]}}]}
        with mock.patch.object(script_gen, "ask_writer", side_effect=[json.dumps(data, ensure_ascii=False)]) as a:
            p = make(0, layout="analysis", lang="ko", sport="soccer", video_pct=0)
            script_gen.generate(p["id"], log)
        prompt = a.call_args_list[0].args[1]
        self.assertIn("止めて解説", prompt)
        self.assertIn("편한 반말", prompt)
        self.assertIn("問いかけ・コメントのお願い", prompt)
        self.assertNotIn("Hättest du", prompt)
        sc = P.load(p["id"])["scenes"]
        self.assertEqual([s["kind"] for s in sc[:3]], ["image", "video", "video"])   # dừng hình / siêu chậm → video
        self.assertEqual(len(sc[1]["freeze"]["marks"]), 2)
        self.assertTrue(sc[2]["slow"])
        self.assertEqual(sc[3]["summary"]["points"][0]["value"], "3.8m")

    def test_luu_va_keo_chinh(self):
        from app.main import app
        p = make(2, layout="analysis")
        P.update(p["id"], lambda pp: pp["scenes"][0].update(
            freeze=A.clean_freeze(FZ), freeze_pos={"key": "k", "t": 1.0, "marks": A.parse_marks(AI, A.clean_freeze(FZ)["marks"])}))
        cl = TestClient(app)
        scenes = P.load(p["id"])["scenes"]
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": scenes}).json()
        self.assertNotIn("manual", r["scenes"][0]["freeze_pos"])            # lưu mà không kéo gì → không coi là chỉnh tay
        scenes = r["scenes"]
        scenes[0]["freeze"] = "{hỏng"                                         # JSON gõ sai → giữ bản cũ
        scenes[0]["freeze_pos"]["marks"][0]["x"] = 0.25
        scenes[1]["summary"] = json.dumps({"title": "t", "points": [{"label": "a", "value": "1"}]})
        scenes[1]["slow"] = True
        r = cl.put(f"/api/projects/{p['id']}", json={"scenes": scenes}).json()
        self.assertEqual(r["scenes"][0]["freeze"]["moment"], FZ["moment"])
        self.assertEqual(r["scenes"][0]["freeze_pos"]["marks"][0]["x"], 0.25)
        self.assertTrue(r["scenes"][0]["freeze_pos"]["manual"])
        self.assertEqual(r["scenes"][1]["summary"]["points"][0]["label"], "a")
        self.assertTrue(r["scenes"][1]["slow"])

    def test_phu_de(self):
        p = make(3, chars=12, layout="analysis", sec=2.0)
        out = C.ROOT / "a.ass"
        layouts.build_ass("analysis", p, p["scenes"], [0, 2, 4], 6.0, out)
        self.assertIn(f"\\pos(540,{A.SUB_Y})", out.read_text(encoding="utf-8"))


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
        p = make(4, chars=10, layout="analysis", lang="ko",
                 voice={"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}, bgm={"file": "", "volume": 0})
        base = P.pdir(p["id"])
        (base / "sources").mkdir(parents=True, exist_ok=True)
        test_video(base / "sources" / "v.mp4")
        (base / "media" / "s04").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (800, 1000), (40, 90, 160)).save(base / "media" / "s04" / "a.jpg")
        it = {"kind": "video", "file": "sources/v.mp4", "start": 1.0}

        def add(pp):
            pp["scenes"][0]["items"] = [dict(it)]
            pp["scenes"][1].update(items=[dict(it)], freeze=A.clean_freeze(FZ))
            pp["scenes"][2].update(items=[dict(it)], slow=True, badge={"label": "x", "value": "0.04초"})
            pp["scenes"][3].update(items=[{"kind": "image", "file": "media/s04/a.jpg"}],
                                   summary=A.clean_summary({"title": "3가지", "points": [{"label": "리드 폭", "value": "3.8m"}]}))
        P.update(p["id"], add)
        tts.synth(p["id"], log)
        msgs = []
        with mock.patch.object(VIS, "provider", lambda: "antigravity"), mock.patch.object(VIS, "ask_json", return_value=AI):
            render.render(p["id"], lambda m, *a: msgs.append(m))
        out = base / P.load(p["id"])["output"]
        self.assertGreater(out.stat().st_size, 20000)
        self.assertTrue(any("dừng ở" in m for m in msgs), msgs[:6])
        self.assertTrue(A.pos_ok(P.load(p["id"])["scenes"][1]))


class Ideas(Case):
    def test_goi_y_theo_bo_cuc(self):
        from app import extras
        got = [{"title": "끝내기 도루 0.04초", "subject": "A", "sport": "baseball", "genre": "biography"},
               {"title": "게겐프레스", "subject": "B", "sport": "basketball", "genre": "sports"}]
        with mock.patch.object(extras, "used_material", return_value=([], [])), \
                mock.patch.object(extras, "told_stories", return_value=[]), \
                mock.patch.object(extras, "ask", return_value=json.dumps(got, ensure_ascii=False)) as a:
            r = extras.suggest_ideas("ko", "", story="money", layout="analysis")
            q = a.call_args.args[0]
            self.assertIn("止めて解説", q)
            self.assertNotIn("雑学・裏話」型を中心", q)
            self.assertEqual({x["layout"] for x in r}, {"analysis"})
            self.assertEqual({x["genre"] for x in r}, {"sports"})
            a.return_value = json.dumps(got, ensure_ascii=False)
            r = extras.suggest_ideas("ko", "", layout="tactics")
            self.assertEqual(r[1]["sport"], "soccer")                          # sa bàn chỉ có sân bóng chày / bóng đá
            r = extras.suggest_ideas("ko", "", layout="")
            self.assertNotIn("layout", r[0])
            self.assertNotIn("止めて解説", a.call_args.args[0])


class TopicKinds(Case):
    def test_kieu_y_tuong_goc_ke(self):
        """🧭 ⚖️ luật lạ / 📈 vô danh → ngôi sao / 🤝 kình địch / 🌏 sốc văn hóa: bỏ khuôn tiền bạc bóng chày, video viết kiểu 雑学."""
        from app import extras
        got = [{"title": "ピッチクロックの真実", "subject": "MLB", "sport": "baseball", "genre": "sports", "story_type": "money"}]
        for kind, word in (("rules", "ルールの裏側"), ("rise", "無名からスターへ"), ("rival", "ライバル・友情"), ("abroad", "カルチャーショック")):
            with mock.patch.object(extras, "used_material", return_value=([], [])), \
                    mock.patch.object(extras, "told_stories", return_value=[]), \
                    mock.patch.object(extras, "ask", return_value=json.dumps(got, ensure_ascii=False)) as a:
                r = extras.suggest_ideas("ja", "プロ野球", story=kind)
            q = a.call_args.args[0]
            self.assertIn(word, q)
            self.assertNotIn("一番伸びた野球動画の型", q)                  # khuôn "tiền & gia đình" bị bỏ
            self.assertNotIn("雑学・裏話」型を中心", q)
            self.assertEqual(r[0]["story_type"], "zatsugaku")
