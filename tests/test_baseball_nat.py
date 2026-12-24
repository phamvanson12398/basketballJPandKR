"""⚾ Bóng chày: Nhật → chỉ cầu thủ Nhật, Hàn → chỉ cầu thủ Hàn."""
import json
from unittest import mock

from app import claude_cli, extras, hot_news, script_gen

from .helpers import Case, log, make
from .test_content import SCRIPT

RULE = {"ja": "主役は日本人だけ", "ko": "主役は韓国人だけ"}
KEEP = {"ja": "鈴木", "ko": "이정후"}
IDEAS = [{"title": "鈴木の契約金の話", "subject": "鈴木", "sport": "baseball", "subject_nat": "JP"},
         {"title": "이정후 아버지의 한마디", "subject": "이정후", "sport": "baseball", "subject_nat": "kr"},
         {"title": "Verlander last game", "subject": "Verlander", "sport": "baseball", "subject_nat": "US"},
         {"title": "二人の投手、海を越えた勝負", "subject": "A・B", "sport": "baseball", "subject_nat": "JP,US"},
         {"title": "国籍なしの企画です", "subject": "不明", "sport": "baseball"}]


class Nat(Case):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(extras, "used_material", return_value=([], []))
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(extras, "told_stories", return_value=[])      # mỗi lần gọi là 1 lượt độc lập
        p.start()
        self.addCleanup(p.stop)

    def call(self, fn, data, mod=extras):
        with mock.patch.object(mod, "ask", return_value=json.dumps(data, ensure_ascii=False)) as a:
            return fn(), a.call_args.args[0]

    def check(self, lang, ideas, prompt):
        self.assertEqual([x["subject"] for x in ideas], [KEEP[lang], "不明"])
        self.assertTrue(RULE[lang] in prompt)
        self.assertFalse(RULE["ko" if lang == "ja" else "ja"] in prompt)

    def test_goi_y_moi_kieu(self):
        for lang in RULE:
            for story in ("any", "money", "spend", "incident"):
                with self.subTest(lang=lang, story=story):
                    self.check(lang, *self.call(lambda: extras.suggest_ideas(lang, "Bóng chày MLB và thế giới", story=story), IDEAS))

    def test_hot_lich_bai_bao(self):
        art = {"title": "記事", "url": "https://a.example/1"}
        for lang in RULE:
            with self.subTest(lang):
                r, q = self.call(lambda: extras.trending_ideas(lang, "baseball"), {"ideas": IDEAS})
                self.check(lang, r["ideas"], q)
                r, q = self.call(lambda: extras.calendar_ideas(lang, "baseball"), {"ideas": IDEAS})
                self.check(lang, r["ideas"], q)
                r, q = self.call(lambda: extras.article_ideas(lang, "baseball"),
                                 {"articles": [dict(art, ideas=IDEAS), dict(art, title="x", ideas=[IDEAS[2]])]})
                self.assertEqual(len(r["articles"]), 1)
                self.check(lang, r["articles"][0]["ideas"], q)
                r, q = self.call(lambda: hot_news.hot_ideas(lang, "baseball", {"items": []}), {"worth": True, "ideas": IDEAS}, claude_cli)
                self.check(lang, r["ideas"], q)

    def test_cho_khac_giu_nguyen(self):
        for lang, niche in (("en", "Baseball MLB"), ("ja", "サッカー")):
            with self.subTest(lang):
                r, q = self.call(lambda: extras.suggest_ideas(lang, niche), IDEAS)
                self.assertEqual(len(r), 5)
                self.assertNotIn("subject_nat", q)
        r, _ = self.call(lambda: extras.trending_ideas("ja", "soccer"), {"ideas": IDEAS})
        self.assertEqual(len(r["ideas"]), 5)

    def test_ban_go_ten_cau_thu_nuoc_ngoai(self):
        r, q = self.call(lambda: extras.suggest_ideas("ja", "野球", request="chuyện của Verlander"), IDEAS)
        self.assertEqual(len(r), 5)
        self.assertIn("名指し", q)

    def test_viet_content(self):
        for lang, who in (("ja", "日本人選手（NPB"), ("ko", "韓国人選手（KBO"), ("en", None)):
            with self.subTest(lang), mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
                script_gen.generate(make(0, lang=lang)["id"], log)
                q = a.call_args_list[0].args[1]
                self.assertTrue((who in q) if who else ("野球の主役" not in q))
