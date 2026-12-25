"""🌍 ⚾ Bóng chày: cầu thủ thế giới · 💰 🥊 Boxing: tiền bạc, chỉ võ sĩ Nhật/Hàn – hai chế độ THÊM, chế độ cũ giữ nguyên."""
import json
from unittest import mock

from app import extras, project as P, script_gen

from .helpers import Case, log, make
from .test_content import SCRIPT

BB_WORLD = {"ja": "Bóng chày – cầu thủ khắp thế giới (MLB, NPB, KBO…)", "ko": "Bóng chày – cầu thủ khắp thế giới (MLB, NPB, KBO…)"}
BB_NAT = "Bóng chày Nhật Bản (プロ野球・NPB, cầu thủ Nhật ở MLB), chỉ cầu thủ Nhật"
BOX_NAT = {"ja": "Boxing Nhật Bản, chỉ võ sĩ Nhật: chỉ chuyện TIỀN BẠC", "ko": "Boxing Hàn Quốc, chỉ võ sĩ Hàn: chỉ chuyện TIỀN BẠC"}
BOX_WORLD = "Boxing khắp thế giới (Mỹ, Mexico…): chỉ chuyện TIỀN ĐẤU"

BB_IDEAS = [{"title": "Kershaw", "subject": "Kershaw", "sport": "baseball", "subject_nat": "US", "topic": "メモ"},
            {"title": "鈴木", "subject": "鈴木", "sport": "baseball", "subject_nat": "JP"}]
BOX_IDEAS = [{"title": "井上の報酬", "subject": "井上尚弥", "sport": "boxing", "subject_nat": "JP"},
             {"title": "홍수환 대전료", "subject": "홍수환", "sport": "boxing", "subject_nat": "KR"},
             {"title": "Mayweather", "subject": "Mayweather", "sport": "boxing", "subject_nat": "US"}]


class Scope(Case):
    def setUp(self):
        super().setUp()
        for name, val in (("used_material", ([], [])), ("told_stories", [])):
            p = mock.patch.object(extras, name, return_value=val)
            p.start()
            self.addCleanup(p.stop)

    def call(self, niche, ideas, lang="ja", story="any"):
        with mock.patch.object(extras, "ask", return_value=json.dumps(ideas, ensure_ascii=False)) as a:
            r = extras.suggest_ideas(lang, niche, story=story)
            return r, a.call_args.args[0]

    def test_bong_chay_the_gioi(self):
        for lang in ("ja", "ko"):
            with self.subTest(lang):
                r, q = self.call(BB_WORLD[lang], BB_IDEAS, lang)
                self.assertEqual([x["subject"] for x in r], ["Kershaw", "鈴木"])      # cầu thủ Mỹ không bị loại
                self.assertIn("世界中の野球選手を主役にする", q)
                self.assertNotIn("主役は日本人だけ", q)
                self.assertNotIn("主役は韓国人だけ", q)
                self.assertTrue(all(extras.scope_of(x) == "world" for x in r))

    def test_bong_chay_cu_giu_nguyen(self):
        r, q = self.call(BB_NAT, BB_IDEAS)
        self.assertEqual([x["subject"] for x in r], ["鈴木"])
        self.assertIn("主役は日本人だけ", q)
        self.assertNotIn("世界中の野球選手を主役にする", q)
        self.assertEqual(extras.scope_of(r[0]), "")

    def test_boxing_tien_bac_trong_nuoc(self):
        for lang, keep in (("ja", "井上尚弥"), ("ko", "홍수환")):
            with self.subTest(lang):
                r, q = self.call(BOX_NAT[lang], BOX_IDEAS, lang, story="salary")
                self.assertEqual([x["subject"] for x in r], [keep])
                self.assertIn("日本人ボクサーだけ" if lang == "ja" else "韓国人ボクサーだけ", q)
                self.assertIn("ファイトマネーの中身", q)
                self.assertNotIn("世界中のボクシングの話を対象にする", q)
                self.assertEqual(r[0]["story_type"], "money")
                self.assertEqual(extras.scope_of(r[0]), "nat")

    def test_boxing_cu_giu_nguyen(self):
        r, q = self.call(BOX_WORLD, BOX_IDEAS, story="money")
        self.assertEqual(len(r), 3)
        self.assertIn("世界中のボクシングの話を対象にする", q)
        self.assertNotIn("ボクサーだけ", q)

    def _gen(self, **kw):
        pid = make(0, **kw)["id"]
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
            script_gen.generate(pid, log)
        return a.call_args_list[0].args[1]

    def _topic(self, pid_kw, mark):
        p = make(0, **pid_kw)
        P.update(p["id"], lambda pp: pp.__setitem__("topic", extras.SCOPE_MARK[mark] + "\nメモ"))
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
            script_gen.generate(p["id"], log)
        return a.call_args_list[0].args[1]

    def test_viet_content(self):
        q = self._topic({}, "world")                                  # ⚾ thế giới: không ép cầu thủ Nhật
        self.assertIn("野球の主役（世界の選手）", q)
        self.assertNotIn("日本人選手（NPB / MLB）", q)
        self.assertIn("日本人選手（NPB / MLB）", self._gen())          # ⚾ cũ giữ nguyên
        q = self._topic({"sport": "boxing", "lang": "ko"}, "nat")      # 🥊 chỉ võ sĩ Hàn
        self.assertIn("韓国人ボクサーだけ", q)
        self.assertNotIn("ボクサーだけ", self._gen(sport="boxing"))      # 🥊 cũ: khắp thế giới
