"""⏳ Ý tưởng 💴 lương, thưởng, tiền & chuyện đời: đào theo mốc thời gian, mốc đã đào để lần sau, mốc cạn nghỉ lâu."""
import json
import random
from unittest import mock

from app import eras as ER, extras

from .helpers import Case


def J(*items):
    return json.dumps([{"title": t, "subject": t, "sport": "baseball", "year": y} for t, y in items], ensure_ascii=False)


class Eras(Case):
    def test_moc(self):
        s = ER.slots(2026)
        self.assertEqual(s[0], ("1980〜1984", 1980, 1984))
        self.assertIn(("2012", 2012, 2012), s)
        self.assertEqual(s[-1][0], "2026")

    def test_chon_tron_xa_gan_va_doi_moc(self):
        k = ER.key("tiktok", "ja", "salary", "野球")
        a = ER.pick(k, 2, rng=random.Random(1))
        self.assertTrue(a[0][1] < 2012 <= a[1][1])                      # 1 mốc xa + 1 mốc gần
        ER.record(k, a, [{"year": a[0][1]}, {"year": a[1][1]}])
        seen = {x[0] for x in a}
        for _ in range(4):                                                # đào lần lượt: không lặp mốc vừa đào
            b = ER.pick(k, 2, rng=random.Random(2))
            self.assertFalse(seen & {x[0] for x in b})
            ER.record(k, b, [{"year": x[1]} for x in b])
            seen |= {x[0] for x in b}

    def test_moc_can_nghi_lau_hon(self):
        k = ER.key("tiktok", "ja", "money", "野球")
        allp = ER.slots()
        for s in allp:                                                    # đào hết 1 lượt
            ER.record(k, [s], [{"year": s[1]}], now=1000.0)
        ER.record(k, [allp[0]], [{"year": 2020}], now=2000.0)           # ⟶ mốc 1980 không ra ý tưởng → cạn
        ER.record(k, [allp[1]], [{"year": allp[1][1]}], now=2000.0)
        order = [x[0] for x in ER.pick(k, 1, rng=random.Random(0))]
        self.assertNotIn(allp[0][0], order)
        st = json.loads(ER._file().read_text(encoding="utf-8"))[k]
        self.assertEqual(st[allp[0][0]]["dry"], 1)
        ER.record(k, [allp[2]], [{"title": "không ghi năm"}], now=3000.0)  # AI không ghi năm → không coi là cạn
        self.assertEqual(json.loads(ER._file().read_text(encoding="utf-8"))[k][allp[2][0]]["dry"], 0)

    def test_gan_vao_goi_y_kieu_tien(self):
        info = {}
        with mock.patch.object(extras, "ask", return_value=J(("A選手の契約金", 1997), ("B選手の仕送り", 2019), ("C", 2019))) as a:
            r = extras.suggest_ideas("ja", "野球", count=3, story="money", info=info)
        p = a.call_args.args[0]
        self.assertIn("今回掘る時代", p)
        self.assertEqual(len(info["eras"]), 2)
        for e in info["eras"]:
            self.assertIn(f"{e}年", p)
        self.assertEqual(len(r), 3)
        self.assertEqual(sum(info["era_hits"].values()) <= 3, True)

    def test_kieu_khac_va_tu_go_yeu_cau_khong_dung_moc(self):
        for kw in ({"story": "any"}, {"story": "money", "request": "大谷の話"}):
            info = {}
            with mock.patch.object(extras, "ask", return_value=J(("A", 2000))) as a:
                extras.suggest_ideas("ja", "野球", count=1, info=info, **kw)
            self.assertNotIn("今回掘る時代", a.call_args.args[0])
            self.assertNotIn("eras", info)
