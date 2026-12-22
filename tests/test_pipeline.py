"""🤖 Hàng đợi tự chạy + ⏱️ luật 55 giây."""
import json
from unittest import mock

from app import extend, jobs, pause, pipeline
from app import project as P
from app.config import save_settings

from .helpers import Case, log, make, text

ANSWER = {"scenes": [{"after": 3, "chunks": [text(30, 91)], "tts": "あ", "image_query": "山田"},
                     {"after": 5, "chunks": [text(30, 92)], "tts": "い", "image_query": "山田"}],
          "sources": [{"title": "記事", "url": "https://example.com"}]}


class Flow(Case):
    def setUp(self):
        super().setUp()
        self.steps = []
        self.sec = 7.0
        real = pipeline._fn

        def fake(step):
            def run(pid, log):
                self.steps.append(step)
                if step == "extend":
                    return real("extend")(pid, log)

                def apply(p):
                    if step == "script":
                        p["scenes"] = make(9)["scenes"]
                    for s in p["scenes"]:
                        if step == "tts" and not s.get("audio"):
                            s.update(audio="a.wav", duration=self.sec)
                        if step == "media" and not s.get("items"):
                            s["items"] = [{"kind": "image", "file": "x.jpg"}]
                    if step == "render":
                        p["output"] = "render/out.mp4"
                        (P.pdir(pid) / "render").mkdir(exist_ok=True)
                        (P.pdir(pid) / "render" / "out.mp4").write_bytes(b"mp4")
                    if step == "tiktok":
                        p["tiktok"] = {"captions": [{"ja": "t"}], "caption": "t", "hashtags": []}
                P.update(pid, apply)
            return run
        self.fact = mock.Mock()
        for p in (mock.patch.object(pipeline, "_fn", fake), mock.patch.object(pause, "paused", lambda: False),
                  mock.patch.object(extend, "ask_writer", lambda *a, **k: json.dumps(ANSWER)),
                  mock.patch("app.script_gen.fact_check", self.fact)):
            p.start()
            self.addCleanup(p.stop)

    def run_all(self, pid, until=("done", "error", "waiting"), rounds=40):
        for _ in range(rounds):
            pipeline.tick()
            if P.load(pid)["auto"]["state"] in until:
                return P.load(pid)
            jobs.wait(pid, 5)
        self.fail(f"hàng đợi không kết thúc, các bước: {self.steps}")

    def start(self, mode="full", **kw):
        p = make(**kw)
        with mock.patch.object(pipeline, "kick"):
            pipeline.set_auto(p["id"], mode)
        return p["id"]

    def test_chay_het(self):
        p = self.run_all(self.start())
        self.assertEqual(p["auto"]["state"], "done", p["auto"])
        self.assertEqual(self.steps, ["tts", "media", "render", "tiktok"])
        self.assertTrue(p["exported"])

    def test_dung_o_duyet(self):
        pid = self.start("review", script_approved=False)
        self.assertEqual(self.run_all(pid)["auto"]["state"], "waiting")
        self.assertEqual(self.steps, [])

    def test_ngan_thi_viet_them_roi_chay_tiep(self):
        self.sec = 5.0                        # 10 cảnh × 5s = 50s < 55s → chèn 2 cảnh = 60s
        p = self.run_all(self.start())
        self.assertEqual(p["auto"]["state"], "done", p["auto"])
        self.assertEqual(self.steps, ["tts", "extend", "tts", "media", "render", "tiktok"])
        self.assertEqual([s["id"] for s in p["scenes"]][:8], ["s01", "s02", "s03", "s11", "s04", "s05", "s12", "s06"])
        self.assertEqual(p["scenes"][-1]["id"], "s10")
        self.fact.assert_called_once()

    def test_viet_them_van_thieu_thi_bo(self):
        self.sec = 3.0
        p = self.run_all(self.start())
        self.assertEqual(p["auto"]["state"], "error")
        self.assertIn("đã tự viết thêm 1 lần", p["auto"]["error"])
        self.assertEqual(self.steps, ["tts", "extend", "tts"])

    def test_tat_viet_them(self):
        save_settings({"tts_extend": False})
        self.sec = 5.0
        self.assertEqual(self.run_all(self.start())["auto"]["state"], "error")
        self.assertEqual(self.steps, ["tts"])

    def test_viet_them_o_che_do_duyet_thi_cho_duyet_lai(self):
        self.sec = 5.0
        p = self.run_all(self.start("review"))
        self.assertEqual(p["auto"]["state"], "waiting")
        self.assertEqual(len(p["scenes"]), 12)
        P.update(p["id"], lambda pp: (pp.__setitem__("script_approved", True)))
        self.assertEqual(self.run_all(p["id"], until=("done", "error"))["auto"]["state"], "done")

    def test_kiem_tra_loi_thi_bo_canh_moi(self):
        self.fact.side_effect = RuntimeError("mất mạng")
        self.sec = 5.0
        p = self.run_all(self.start())
        self.assertEqual(p["auto"]["state"], "error")
        self.assertEqual(len(p["scenes"]), 10)

    def test_video_cu_ngan_van_xuat_lai_duoc(self):
        """Video cũ dưới 55s đã đủ ảnh: đổi bố cục / sửa ảnh rồi xuất lại không bị luật 55s chặn."""
        p = make(sec=4.0, images=True, output="render/old.mp4")
        with mock.patch.object(pipeline, "kick"):
            self.assertTrue(pipeline.start_rerender(p["id"]))
        self.assertEqual(self.run_all(p["id"])["auto"]["state"], "done")
        self.assertNotIn("extend", self.steps)


class Short(Case):
    def test_quy_ve_1x(self):
        self.assertTrue(pipeline.too_short(make(sec=5.0, voice={"speed": 1.05})))       # 52,5s
        self.assertFalse(pipeline.too_short(make(sec=5.0, voice={"speed": 1.1})))        # đúng 55s
        self.assertFalse(pipeline.too_short(make(sec=4.0, duration=45)))                 # video đặt 45s thì không xét
        save_settings({"tts_min_sec": 0})
        self.assertFalse(pipeline.too_short(make(sec=1.0)))

    def test_doc_them_chi_doc_canh_moi(self):
        p = make(sec=5.0, auto={"did": ["extend"]})
        P.update(p["id"], lambda pp: pp["scenes"].insert(3, {"id": "s11", "chunks": ["新"], "tts": "新"}))
        with mock.patch("app.tts.synth") as synth:
            pipeline._tts(p["id"], log)
            self.assertEqual(synth.call_args.kwargs["only"], ["s11"])
            P.update(p["id"], lambda pp: pp["auto"].__setitem__("did", []))
            pipeline._tts(p["id"], log)
            self.assertIsNone(synth.call_args.kwargs["only"])

    def test_chen_canh(self):
        old = make(4)["scenes"]
        old[1]["rank"] = 2
        out, ids = extend.insert(old, [{"after": 0, "chunks": ["a"]}, {"after": 99, "chunks": ["b"]}, {"after": "x", "chunks": ["c"]},
                                       {"after": 2, "chunks": ["d"]}, {"after": 2, "chunks": []}, "rác"])
        self.assertEqual((out[0]["id"], out[-1]["id"]), ("s01", "s04"))       # câu mở đầu & câu kết giữ nguyên chỗ
        self.assertEqual(["".join(s["chunks"]) for s in out if s["id"] in ids], ["a", "d", "b", "c"])
        self.assertEqual(next(s for s in out if s["chunks"] == ["d"])["rank"], 2)
        self.assertEqual(len({s["id"] for s in out}), len(out))

    def test_prompt_viet_them_moi_ngon_ngu(self):
        from app.languages import LANGS
        for lang in LANGS:
            with self.subTest(lang), mock.patch.object(extend, "ask_writer", return_value=json.dumps(ANSWER)) as ask, \
                    mock.patch("app.script_gen.fact_check"):
                p = make(sec=5.0, lang=lang)
                extend.run(p["id"], log)
                self.assertIn("50秒しかなく", ask.call_args.args[1])
                self.assertEqual(len(P.load(p["id"])["scenes"]), 12)
