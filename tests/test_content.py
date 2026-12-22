"""✍️ Viết content, ✨ biên tập, 🔍 kiểm tra sự thật, 🎯 chữ to ảnh mở đầu (AI trả lời giả)."""
import json
from unittest import mock

from app import cover, script_gen
from app import project as P
from app.config import save_settings
from app.languages import LANGS

from .helpers import Case, log, make

SCRIPT = {"title": "題名", "screen": {}, "sources": [], "voice": {},
          "scenes": [{"chunks": ["年俸40億円を断った"], "tts": "a", "cover": {"query": "山田 札束", "text": "年俸40億円", "money": True}},
                     {"chunks": ["その理由は家族だった"], "tts": "b"}, {"chunks": ["彼は今も後悔していない"], "tts": "c"}]}


def ai(*answers):
    return mock.patch.object(script_gen, "ask_writer", side_effect=[json.dumps(a, ensure_ascii=False) for a in answers])


class Write(Case):
    def test_moi_mon_moi_kieu_moi_nuoc(self):
        """Prompt ghép được cho mọi môn × kiểu chuyện (tiếng Nhật) và mọi ngôn ngữ, không thiếu chỗ điền."""
        save_settings({"retention_edit": True, "fact_check": True})
        combos = [("ja", "sports", sp, t) for sp, ts in script_gen.STORY_TYPES_BY_SPORT.items() for t in ts]
        combos += [(lg, g, "baseball" if g == "sports" else "other", "auto") for lg in LANGS for g in script_gen.GENRES]
        for lang, genre, sport, kind in combos:
            with self.subTest(lang=lang, genre=genre, sport=sport, kind=kind), ai(SCRIPT, {}, {}) as a:
                p = make(0, lang=lang, genre=genre, sport=sport, story_type=kind)
                script_gen.generate(p["id"], log)
                self.assertEqual(len(P.load(p["id"])["scenes"]), 3)
                self.assertEqual(a.call_count, 3)            # viết → biên tập → kiểm tra

    def test_viet_lai_theo_gop_y(self):
        p = make()
        with ai(SCRIPT, {}) as a:
            script_gen.generate(p["id"], log, feedback="ngắn hơn")
        self.assertIn("ngắn hơn", a.call_args_list[0].args[1])


class CoverText(Case):
    def setUp(self):
        super().setUp()
        self.p = make(3)
        P.update(self.p["id"], lambda pp: pp["scenes"][0].update(chunks=["年俸40億円を断った"], cover={"query": "q", "text": "年俸40億円"}))

    def text(self):
        return P.load(self.p["id"])["scenes"][0]["cover"].get("text")

    def test_doi_cau_mo_dau_thi_doi_chu_to(self):
        with ai({"hooks": [{"chunks": ["借金3億円の男がいる"], "tts": "x", "cover_text": "借金3億円"}], "chosen_hook": 0}):
            script_gen.retention_edit(self.p["id"], log)
        self.assertEqual(self.text(), "借金3億円")

    def test_doi_cau_mo_dau_ma_khong_co_chu_moi(self):
        with ai({"hooks": [{"chunks": ["彼は消えた"], "tts": "x"}], "chosen_hook": 0}):
            script_gen.retention_edit(self.p["id"], log)
        self.assertIsNone(self.text())

    def test_kiem_tra_su_that(self):
        for res, want in (({"status": "ok"}, "年俸40億円"), ({"status": "fixed", "text": "年俸4億円"}, "年俸4億円"),
                          ({"status": "unsure"}, None), (None, None)):
            with self.subTest(res), ai({"scenes": [{"no": i, "status": "ok"} for i in (1, 2, 3)], "cover_text": res}) as a:
                P.update(self.p["id"], lambda pp: (pp["scenes"][0].__setitem__("cover", {"query": "q", "text": "年俸40億円"}),
                                                   [s.pop("fact", None) for s in pp["scenes"]]))
                script_gen.fact_check(self.p["id"], log)
                self.assertIn('"cover_text": "年俸40億円"', a.call_args.args[1])
                self.assertEqual(self.text(), want)

    def test_ban_sua_loi_canh_1(self):
        from app import main
        sc = P.load(self.p["id"])["scenes"]
        sc[0]["chunks"] = ["年俸40億円をきっぱり断った"]
        main.put_project(self.p["id"], {"scenes": sc})
        self.assertEqual(self.text(), "年俸40億円")            # số vẫn còn trong lời → giữ
        sc[0]["chunks"] = ["年俸4億円を断った"]
        main.put_project(self.p["id"], {"scenes": sc})
        self.assertIsNone(self.text())                          # số đã đổi → bỏ chữ cũ

    def test_clean(self):
        self.assertEqual(cover.clean("x"), {})
        self.assertEqual(cover.clean({"text": " 年俸40億円 ", "money": 1}), {"text": "年俸40億円", "money": True})
