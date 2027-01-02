"""📊 Số liệu MLB + 🎲 mô phỏng mùa giải (dữ liệu giả, không cần mạng)."""
import unittest

from app import mlbdata as M, mlbsim as S


def c(i, name, year, pos, bat=0.0, pitch=0.0, PA=0, G=0, GS=0, IP=0):
    return {"id": str(i), "name": name, "year": year, "teams": ["SEA"], "pos": pos, "bat": bat, "pitch": pitch, "PA": PA,
            "G": G, "GS": GS, "IPouts": IP, "pitcher": IP > 0, "war": round(bat + pitch, 2),
            "war162": round((bat + pitch) * 162 / M.SHORT_SEASONS.get(year, 162), 2)}


class Sim(unittest.TestCase):
    def test_trung_binh_va_ky_luc(self):
        r = S.simulate(131.0, marks={"record": 116})
        self.assertAlmostEqual(r["mean"], 131, delta=1)
        self.assertGreater(r["prob"]["record"], 0.95)
        self.assertEqual(sum(r["hist"].values()), 10000)
        self.assertLessEqual(r["p10"], r["median"])
        self.assertLessEqual(r["median"], r["p90"])
        self.assertEqual(S.simulate(81)["mean"], S.simulate(81)["mean"])      # cùng seed → cùng kết quả
        self.assertLess(S.simulate(81)["prob"]["record"], 0.01)

    def test_doi_thay_the(self):
        self.assertAlmostEqual(M.expected_wins(0), 47.6, delta=0.1)
        self.assertAlmostEqual(M.expected_wins(50), 97.6, delta=0.1)
        self.assertEqual(S.pct(0.8912), "89%")
        self.assertEqual(S.pct(0.004), "1%未満")


class Team(unittest.TestCase):
    def test_xep_doi_hinh(self):
        cands = [c(1, "Ohtani", 2023, "TWP", bat=6.0, pitch=4.0, PA=599, G=23, GS=23, IP=396),
                 c(2, "Ichiro", 2004, "RF", bat=9.2, PA=762), c(3, "Matsui", 2004, "LF", bat=5.0, PA=680),
                 c(4, "Iwakuma", 2013, "P", pitch=7.0, G=33, GS=33, IP=657), c(5, "Uehara", 2013, "P", pitch=3.5, G=73, IP=222),
                 c(6, "Darvish", 2020, "P", pitch=2.8, G=12, GS=12, IP=229)]
        cands += [c(2, "Ichiro", 2001, "RF", bat=7.7, PA=738)]                     # mùa khác của cùng người
        peak = M.peak_seasons(cands)
        self.assertEqual([x["year"] for x in peak if x["name"] == "Ichiro"], [2004])
        self.assertEqual(peak[0]["name"], "Ohtani")                              # WAR thật, không quy đổi
        pos = {"1": {"DH": 140}, "2": {"RF": 160}, "3": {"LF": 150}}
        t = M.build_team(peak, lambda x: pos.get(x["id"], {x["pos"]: 1}))
        slots = {x["slot"]: x["name"] for x in t["lineup"]}
        self.assertEqual(slots, {"LF": "Matsui", "RF": "Ichiro", "DH": "Ohtani"})
        self.assertEqual([x["name"] for x in t["sp"]], ["Iwakuma", "Ohtani", "Darvish"])   # Ohtani vừa đánh vừa ném
        self.assertEqual([x["name"] for x in t["rp"]], ["Uehara"])
        self.assertIn("C", t["empty"])
        self.assertEqual(t["empty"].count("SP"), 2)
        # 2020 (60 trận) quy về 162: Darvish 2.8 → 7.56
        self.assertAlmostEqual(t["war"], 6.0 + 9.2 + 5.0 + 7.0 + 4.0 + 2.8 * 162 / 60 + 3.5, delta=0.1)


if __name__ == "__main__":
    unittest.main()
