"""🇫🇷 / 🏴 Tab Pháp và tab Anh: bóng đá + boxing có đủ ngách như tab Đức; viết content có luật & mẫu riêng từng tiếng."""
import json
import re
from pathlib import Path
from unittest import mock

from app import extras, main, script_gen
from app import refs as R
from app.languages import LANGS

from .helpers import Case, log, make
from .test_content import SCRIPT

JS = (Path(main.__file__).parent / "static/app.js").read_text(encoding="utf-8")


def tab(lang):
    i = JS.index(f"  {lang}: [[")
    return JS[i:JS.index("]],", i)]


def chip(lang, label, sp):
    m = re.search(r'\["' + re.escape(label) + r'", \'' + sp + r'\', \'sports\', "([^"]+)"(?:, "(\w+)")?\]', tab(lang))
    assert m, (lang, label)
    return m.group(1), m.group(2) or "any"


CASES = {"fr": ("Pháp", "🇫🇷", "フランス人", "FR", "Ligue 1 / Ligue 2", "Fontaine", "Cerdan"),
         "en_gb": ("Anh", "🏴", "イギリス人", "ENG", "Premier League / EFL", "Pickles", "Henry Cooper")}


class FrGb(Case):
    def ask(self, lang, n, story, ideas):
        extras._save_history([])
        with mock.patch.object(extras, "ask", return_value=json.dumps(ideas, ensure_ascii=False)) as a:
            r = extras.suggest_ideas(lang, n, count=len(ideas), story=story)
        return r, a.call_args_list[0].args[0]

    def test_bong_da(self):
        for lang, (nat, flag, who, code, *_ ) in CASES.items():
            ideas = [{"title": "A", "subject": "Home", "subject_nat": code, "sport": "soccer"},
                     {"title": "B", "subject": "Foreign", "subject_nat": "BR", "sport": "soccer"}]
            for label, st in ((f"{flag} Bóng đá: chỉ cầu thủ {nat}", "any"), ("💰 Bóng đá: lương & tiền thưởng", "salary"),
                              ("👨‍👩‍👧 Bóng đá: bố mẹ & vợ con", "family"), ("💸 Bóng đá: tiêu phung phí chịu chơi", "spend"),
                              ("💴 Bóng đá: lương, gia đình & chuyện đời", "money")):
                n, story = chip(lang, label, "soccer")
                self.assertEqual(story, st)
                r, q = self.ask(lang, n, story, ideas)
                self.assertIn("のサッカー選手・監督だけ", q, (lang, label))
                self.assertIn(f"企画の主役は{who}", q, (lang, label))
                self.assertEqual([x["subject"] for x in r], ["Home"], (lang, label))
            n, story = chip(lang, "🔥 Bóng đá: hồi sinh", "soccer")
            self.assertEqual(self.ask(lang, n, story, ideas[:1])[0][0]["story_type"], "comeback")
            n, story = chip(lang, "👋 Bóng đá: chia tay giải nghệ", "soccer")
            self.assertEqual(self.ask(lang, n, story, ideas[:1])[0][0]["story_type"], "farewell")
            n, story = chip(lang, "🌍 Bóng đá: cầu thủ thế giới", "soccer")
            r, q = self.ask(lang, n, story, ideas)
            self.assertNotIn("のサッカー選手・監督だけ", q)
            self.assertEqual(len(r), 2)

    def test_boxing(self):
        for lang, (nat, flag, who, code, *_ ) in CASES.items():
            ideas = [{"title": "A", "subject": "Home", "subject_nat": code, "sport": "boxing"},
                     {"title": "B", "subject": "Foreign", "subject_nat": "US", "sport": "boxing"}]
            for label in (f"🥊 Boxing {nat}: chỉ võ sĩ {nat}", f"💰 Boxing {nat}: tiền đấu & tiền thưởng"):
                n, story = chip(lang, label, "boxing")
                r, q = self.ask(lang, n, story, ideas)
                self.assertIn(f"{who}ボクサー", q)
                self.assertEqual([x["subject"] for x in r], ["Home"], (lang, label))
                self.assertEqual(extras.scope_of(r[0]), "nat")
            n, story = chip(lang, "🌍 Boxing: thế giới", "boxing")
            r, q = self.ask(lang, n, story, ideas)
            self.assertIn("世界中のボクシングの話", q)
            self.assertEqual(len(r), 2)

    def test_viet_content(self):
        for lang, (nat, flag, who, code, league, s_soccer, s_box) in CASES.items():
            for sp, must, sample in (("soccer", league, s_soccer), ("boxing", "の視聴者向け", s_box)):
                pid = make(0, sport=sp, lang=lang)["id"]
                with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
                    script_gen.generate(pid, log)
                q = a.call_args_list[0].args[1]
                self.assertIn(must, q, (lang, sp))
                self.assertIn(sample, q, (lang, sp))
                self.assertIn("動画の視聴維持", q, (lang, sp))
                self.assertIn("【書き手の役】", q)
                self.assertNotIn("Jリーグ / Kリーグ", q)
            for k in ("money", "comeback", "farewell"):
                self.assertTrue(R.pick(lang, "sports", "soccer", kind=k)[0]["id"].startswith(lang[:2] if lang == "fr" else "gb_"))
        for lang in ("ja", "ko", "de", "en"):                       # tiếng khác không bị mẫu Pháp / Anh chen vào
            for k in (None, "money", "comeback", "farewell"):
                self.assertFalse([x for x in R.pick(lang, "sports", "soccer", kind=k) if x["id"].startswith(("fr_", "gb_"))])
        self.assertIn("【書き手の役】", LANGS["fr"]["rules"])
        self.assertIn("【書き手の役】", LANGS["en_gb"]["rules"])

    def test_viet_content_chi_cau_thu_trong_nuoc(self):
        from app import project as P
        for lang, mark, who in (("fr", "fr_nat", "フランス人"), ("en_gb", "gb_nat", "イギリス人"), ("de", "de_nat", "ドイツ人")):
            p = make(0, sport="soccer", lang=lang)
            P.update(p["id"], lambda pp: pp.__setitem__("topic", extras.SCOPE_MARK[mark] + "\nメモ"))
            with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
                script_gen.generate(p["id"], log)
            self.assertIn(f"## サッカーの主役（{who}選手だけ）", a.call_args_list[0].args[1])
