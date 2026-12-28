"""🇩🇪 ⚽ Tab Đức: các nút bóng đá giống bóng chày Nhật / Hàn (chỉ cầu thủ Đức, hồi sinh, giải nghệ, 💴, 👨‍👩‍👧, 💰, 💸, 🌍)."""
import json
import re
from pathlib import Path
from unittest import mock

from app import extras, main, script_gen

from .helpers import Case

JS = (Path(main.__file__).parent / "static/app.js").read_text(encoding="utf-8")
DE = JS[JS.index("  de: [["):JS.index("]],", JS.index("  de: [["))]
IDEAS = [{"title": "Müllers Vater und das erste Gehalt", "subject": "Thomas Müller", "subject_nat": "DE", "sport": "soccer"},
         {"title": "Kanes Millionen-Villa", "subject": "Harry Kane", "subject_nat": "GB", "sport": "soccer"},
         {"title": "Kroos und seine Oma", "subject": "Toni Kroos", "sport": "soccer"}]


def chip(label):
    m = re.search(r'\["' + re.escape(label) + r'", \'soccer\', \'sports\', "([^"]+)"(?:, "(\w+)")?\]', DE)
    assert m, label
    return m.group(1), m.group(2) or "any"


class DeSoccer(Case):
    def test_du_nut(self):
        for label, story in (("🇩🇪 Bóng đá: chỉ cầu thủ Đức", "any"), ("🔥 Bóng đá: hồi sinh", "any"),
                             ("👋 Bóng đá: chia tay giải nghệ", "any"), ("💴 Bóng đá: lương, gia đình & chuyện đời", "money"),
                             ("👨‍👩‍👧 Bóng đá: bố mẹ & vợ con", "family"), ("💰 Bóng đá: lương & tiền thưởng", "salary"),
                             ("💸 Bóng đá: tiêu phung phí chịu chơi", "spend"), ("🌍 Bóng đá: cầu thủ thế giới", "any")):
            n, st = chip(label)
            self.assertEqual(st, story, label)
            self.assertEqual(extras.soccer_de_nat(n, "de"), not label.startswith("🌍"), label)
        for old in ("💴 Tiền & gia đình", "💸 Chịu chơi", "💶 Gehalt-Check"):          # nút cũ giữ nguyên
            self.assertIn(f"['{old}', 'soccer'", DE)

    def ask(self, label):
        n, story = chip(label)
        extras._save_history([])
        with mock.patch.object(extras, "ask", return_value=json.dumps(IDEAS, ensure_ascii=False)) as a:
            r = extras.suggest_ideas("de", n, count=3, story=story)
        return r, a.call_args_list[0].args[0]

    def test_chi_cau_thu_duc(self):
        r, q = self.ask("💰 Bóng đá: lương & tiền thưởng")
        self.assertIn("ドイツ人のサッカー選手・監督だけ", q)
        self.assertIn("Handgeld", q)
        self.assertIn("年俸・契約金・賞金・ボーナス", q)                    # đúng kiểu 💰
        self.assertEqual([x["subject"] for x in r], ["Thomas Müller", "Toni Kroos"])   # Kane (GB) bị lọc
        self.assertTrue(all(x["story_type"] == "money" for x in r))
        self.assertEqual(extras.scope_of(r[0]), "de_nat")
        _, q = self.ask("👨‍👩‍👧 Bóng đá: bố mẹ & vợ con")
        self.assertIn("企画はすべて「家族の話」", q)
        _, q = self.ask("💸 Bóng đá: tiêu phung phí chịu chơi")
        self.assertIn("豪快すぎるお金の使い方", q)

    def test_the_gioi_khong_loc(self):
        r, q = self.ask("🌍 Bóng đá: cầu thủ thế giới")
        self.assertNotIn("ドイツ人のサッカー選手・監督だけ", q)
        self.assertEqual(len(r), 3)
        self.assertEqual(extras.scope_of(r[1]), "")

    def test_viet_content(self):
        self.assertIn('if p.get("sport") == "soccer" and scope == "de_nat"', Path(script_gen.__file__).read_text(encoding="utf-8"))
        self.assertIn("ドイツ人のサッカー選手", script_gen.SOCCER_DE_NAT_LEAD)
        self.assertFalse(extras.soccer_de_nat("Bóng đá Đức, chỉ cầu thủ Đức", "ja"))       # chỉ tab Đức
        self.assertFalse(extras.soccer_de_nat("Bóng đá (không chỉ cầu thủ Đức)", "de"))


from app import project as P
from app import refs as R

from .helpers import log, make
from .test_content import SCRIPT


class DeWriting(Case):
    """✍️ Viết content tiếng Đức hay như Nhật / Hàn: mẫu tiếng Đức, luật bóng đá kiểu Đức, nhịp giữ người xem, 🔥 / 👋."""

    def gen(self, **kw):
        pid = make(0, sport="soccer", **kw)["id"]
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
            script_gen.generate(pid, log)
        return a.call_args_list[0].args[1]

    def test_mau_tieng_duc(self):
        ids = lambda lang, kind=None: [x["id"] for x in R.pick(lang, "sports", "soccer", kind=kind)]
        self.assertEqual(ids("de")[0], "de_klopp_zatsugaku")
        self.assertEqual(ids("de", "money")[0], "de_klose_money")
        self.assertEqual(ids("de", "comeback")[0], "de_goetze_comeback")
        self.assertEqual(ids("de", "farewell")[0], "de_mueller_farewell")
        for lang in ("ja", "ko"):                                   # Nhật / Hàn không bị mẫu tiếng Đức chen vào
            for k in (None, "money", "comeback", "farewell"):
                self.assertFalse([i for i in ids(lang, k) if i.startswith("de_")], (lang, k))
        self.assertNotIn("umpire_revenge", ids("ja"))               # ⚡ đã bỏ → không gửi mẫu sự cố

    def test_prompt_tieng_duc(self):
        q = self.gen(lang="de")
        self.assertIn("Bundesliga / 2. Bundesliga", q)               # luật bóng đá kiểu Đức
        self.assertNotIn("Jリーグ / Kリーグ", q)
        self.assertIn("サッカー動画の視聴維持", q)
        self.assertIn("Jürgen Klopp war an einem Tag noch Spieler", q)
        self.assertIn("この言語の語り口の見本", q)
        q = self.gen(lang="ja")                                     # tiếng Nhật giữ nguyên
        self.assertIn("Jリーグ / Kリーグ", q)
        self.assertNotIn("サッカー動画の視聴維持", q)
        self.assertNotIn("Jürgen Klopp", q)

    def test_hoi_sinh_giai_nghe(self):
        q = self.gen(lang="de", story_type="comeback")
        self.assertIn("復活・カムバック", q)
        self.assertIn("Mario Götze war noch nicht fertig", q)
        q = self.gen(lang="de", story_type="farewell")
        self.assertIn("引退・お別れ", q)
        self.assertIn("Thomas Müller war bis zum Schluss", q)
        self.assertEqual(script_gen.story_type({"sport": "soccer", "title": "Sein Abschied aus München"}), "farewell")
        n, _ = chip("🔥 Bóng đá: hồi sinh")
        extras._save_history([])
        with mock.patch.object(extras, "ask", return_value=json.dumps(IDEAS[:1], ensure_ascii=False)):
            r = extras.suggest_ideas("de", n, count=1)
        self.assertEqual(r[0]["story_type"], "comeback")


BOX_IDEAS = [{"title": "Maskes letzter Kampf", "subject": "Henry Maske", "subject_nat": "DE", "sport": "boxing"},
             {"title": "Klitschkos Millionen", "subject": "Wladimir Klitschko", "subject_nat": "UA", "sport": "boxing"}]


def box_chip(label):
    m = re.search(r'\["' + re.escape(label) + r'", \'boxing\', \'sports\', "([^"]+)"(?:, "(\w+)")?\]', DE)
    assert m, label
    return m.group(1), m.group(2) or "any"


class DeBoxing(Case):
    """🇩🇪 🥊 Tab Đức có boxing như Nhật / Hàn."""

    def ask(self, label):
        n, story = box_chip(label)
        extras._save_history([])
        with mock.patch.object(extras, "ask", return_value=json.dumps(BOX_IDEAS, ensure_ascii=False)) as a:
            r = extras.suggest_ideas("de", n, count=2, story=story)
        return r, a.call_args_list[0].args[0]

    def test_chi_vo_si_duc(self):
        for label in ("🥊 Boxing Đức: chỉ võ sĩ Đức", "💰 Boxing Đức: tiền đấu & tiền thưởng", "👨‍👩‍👧 Boxing Đức: bố mẹ & vợ con"):
            r, q = self.ask(label)
            self.assertIn("ドイツ人ボクサーだけ", q)
            self.assertEqual([x["subject"] for x in r], ["Henry Maske"], label)     # Klitschko (UA) bị lọc
            self.assertEqual(extras.scope_of(r[0]), "nat")
        _, q = self.ask("💴 Boxing Đức: lương, gia đình & chuyện đời")
        self.assertIn("Universum / Sauerland", q)
        r, _ = self.ask("🔥 Boxing Đức: hồi sinh / tái xuất")
        self.assertEqual(r[0]["story_type"], "comeback")
        r, _ = self.ask("👋 Boxing Đức: chia tay giải nghệ")
        self.assertEqual(r[0]["story_type"], "farewell")

    def test_the_gioi(self):
        r, q = self.ask("🌍 Boxing: thế giới")
        self.assertNotIn("ドイツ人ボクサーだけ", q)
        self.assertIn("ボクシングの企画だけ", q)
        self.assertEqual(len(r), 2)

    def test_viet_content(self):
        pid = make(0, sport="boxing", lang="de")["id"]
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
            script_gen.generate(pid, log)
        q = a.call_args_list[0].args[1]
        self.assertIn("ドイツの視聴者向け: ドイツの選手", q)
        self.assertIn("Henry Maske. Olympiasieger 1988", q)
        self.assertIn("スポーツ動画の視聴維持", q)
        self.assertNotIn("JBC", q)
        self.assertEqual([x["id"] for x in R.pick("ja", "sports", "boxing") if x["id"].startswith("de_")], [])
        self.assertIn("comeback", script_gen.STORY_TYPES_BY_SPORT["boxing"])
