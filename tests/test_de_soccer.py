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
