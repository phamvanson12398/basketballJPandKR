"""📘 Facebook: video ngắn trên 20 giây, tách riêng với TikTok; TikTok giữ nguyên như cũ."""
import json
from unittest import mock

from app import config as C
from app import extras, main, news_auto, pipeline, platforms as PF, script_gen as SG, stats
from app import project as P

from .helpers import Case, log, make

SCRIPT = json.dumps({"title": "題", "scenes": [{"chunks": ["山田太郎は年俸5億を捨てた。"], "tts": "やまだ", "who": "山田太郎"}] * 9}, ensure_ascii=False)


def write(p):
    """Prompt gửi AI ở bước viết và bước biên tập."""
    q = []

    def ask(p, prompt, *a, **k):
        q.append(prompt)
        return SCRIPT if len(q) == 1 else '{"scenes": [], "hooks": []}'
    with mock.patch.object(SG, "ask_writer", side_effect=ask), mock.patch.object(SG, "fact_check"):
        SG.generate(p["id"], log)
    return q


class Facebook(Case):
    def fb(self, **kw):
        kw.setdefault("duration", 30)
        return make(platform="facebook", **kw)

    def test_tao_video(self):
        for body, pf, sec in (({}, "tiktok", 60), ({"platform": "facebook"}, "facebook", 30), ({"platform": "facebook", "duration": 40}, "facebook", 40),
                              ({"platform": "lạ"}, "tiktok", 60)):
            p = main.create_project({"title": "t", **body})
            self.assertEqual((p["platform"], p["duration"]), (pf, sec))
        self.assertEqual({x["platform"] for x in P.list_all()}, {"tiktok", "facebook"})

    def test_prompt_viet_content(self):
        for lang in ("ja", "ko", "de"):
            for sport, genre in (("baseball", "sports"), ("sumo", "sports"), ("other", "news"), ("soccer", "ranking"), ("history", "history")):
                with self.subTest(lang=lang, sport=sport, genre=genre):
                    kw = {"lang": lang, "sport": sport, "genre": genre, "n_scenes": 1}
                    a, b = write(self.fb(**kw))
                    self.assertIn("Facebook リール用の「超短尺」", a)
                    self.assertIn("約30秒", a)
                    self.assertLess(a.index("超短尺"), a.index("## 出力形式"))
                    self.assertIn("Facebook リール用の超短尺", b)
                    self.assertLess(b.index("Facebook リール用の超短尺"), b.index("## 台本\n"))
                    a, b = write(make(**kw))
                    self.assertNotIn("超短尺", a + b)
                    self.assertNotIn("Facebook リール", a + b)

    def test_qua_ngan(self):
        self.assertTrue(pipeline.too_short(self.fb(n_scenes=9, sec=2.0)))            # 18 giây
        self.assertEqual(pipeline.too_short(self.fb(n_scenes=9, sec=2.6)), "")       # 23,4 giây
        self.assertTrue(pipeline.too_short(make(n_scenes=9, sec=2.6)))               # TikTok vẫn mức 55 giây
        fast = self.fb(n_scenes=10, sec=2.05, voice={"speed": 1.2})                  # 20,5 giây thật, dù quy về 1x là 24,6
        self.assertTrue(pipeline.too_short(fast))

    def test_y_tuong(self):
        idea = {"title": "佐藤の年俸", "genre": "sports", "sport": "soccer", "subject": "佐藤一郎", "topic": "x", "score": 9}
        make(title="佐藤の年俸", sport="soccer")
        q = []

        def ask(prompt, *a, **k):
            q.append(prompt)
            return json.dumps([idea], ensure_ascii=False)
        with mock.patch.object(extras, "ask", side_effect=ask):
            tt = extras.suggest_ideas("de", "bóng đá")
            fb = extras.suggest_ideas("de", "bóng đá", platform="facebook")
            again = extras.suggest_ideas("de", "bóng đá", platform="facebook")
        self.assertEqual((len(tt), len(fb), len(again)), (0, 1, 0))        # đã làm ở TikTok vẫn làm được cho Facebook, nhưng chỉ 1 lần
        self.assertIn("60〜90秒", q[0])
        self.assertNotIn("Facebook リール", q[0])
        self.assertIn("25〜40秒", q[1])
        self.assertNotIn("60〜90秒", q[1])

    def test_so_lieu_tach_rieng(self):
        rec = [{"id": f"{pf}{i}", "lang": "ja", "platform": pf, "views": i * 100, "sec": 30} for pf in ("facebook",) for i in range(7)]
        rec += [{"id": f"t{i}", "lang": "ja", "views": i, "sec": 70} for i in range(3)]
        self.assertEqual(stats.report("ja", rec, "facebook")["n"], 7)
        self.assertEqual(stats.report("ja", rec)["n"], 3)                  # bản ghi cũ chưa có platform = TikTok

    def test_bao_da_lam_tinh_rieng(self):
        job, art = {"platform": "facebook"}, [{"url": "https://a.jp/1", "ideas": [{"title": "x", "score": 5}]}]
        used = {news_auto._norm_url("https://a.jp/1")}
        self.assertEqual(news_auto._pick(art, used, 1), [])
        self.assertEqual(len(news_auto._pick(art, used, 1, job)), 1)
        used.add(news_auto._norm_url(news_auto.ukey("https://a.jp/1", job)))
        self.assertEqual(news_auto._pick(art, used, 1, job), [])

    def test_mau_kenh_khong_lan_thoi_luong(self):
        pipeline.save_preset("tt", {"duration": 90, "video_pct": 40})
        with mock.patch.object(pipeline, "set_auto", side_effect=lambda pid, m: P.load(pid)):
            p = news_auto._create({"platform": "facebook", "preset": "tt", "sport": "soccer"}, {}, {"title": "t"})
            q = news_auto._create({"preset": "tt", "sport": "soccer"}, {}, {"title": "t"})
        self.assertEqual((p["platform"], p["duration"], p["video_pct"]), ("facebook", 30, 40))
        self.assertEqual((q["platform"], q["duration"]), ("tiktok", 90))

    def test_caption_va_xuat(self):
        p = self.fb(title="TikTokの話", output="render/a.mp4")
        with mock.patch.object(SG, "ask", return_value=json.dumps({"captions": [{"ja": "a"}], "hashtags": []})) as m:
            SG.gen_tiktok(p["id"], log)
        prompt = m.call_args[0][0]
        self.assertIn("Facebook運用のプロ", prompt)
        self.assertIn("TikTokの話", prompt)                                 # tên video không bị đổi chữ
        self.assertNotIn("Creative Center", prompt)
        (P.pdir(p["id"]) / "render/a.mp4").write_bytes(b"x")
        d = C.PROJECTS / "_ready"
        d.mkdir()
        with mock.patch.object(pipeline, "ready_dir", return_value=d):
            path = pipeline.export(p["id"])["path"]
        self.assertIn("facebook", path)
        self.assertIn("_FB_JA_", path)

    def test_ban_nuoc_khac_giu_nen_tang(self):
        self.assertTrue(PF.is_fb(extras.create_twin(self.fb()["id"], "ko")))
