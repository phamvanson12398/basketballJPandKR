"""8 ngách mới Nhật / Hàn: nối đủ mọi nơi (luật viết, hashtag, nhạc, gợi ý, tin nóng, giao diện)."""
import json
import re
from pathlib import Path
from unittest import mock

from app import extras, fields, hot_news, main, script_gen

from .helpers import Case, log, make
from .test_content import SCRIPT

NEW = ("prowres", "keirin", "shogi", "celeb", "trot", "chaebol", "lottery")
STATIC = Path(main.__file__).parent / "static"
HTML, JS = (STATIC / "index.html").read_text(encoding="utf-8"), (STATIC / "app.js").read_text(encoding="utf-8")
CHIPS = [(dict(re.findall(r'data-([\w-]+)="([^"]*)"', a))) for a in re.findall(r"<a (data-t=[^>]+)>", HTML)]


class Niches(Case):
    def test_noi_du_moi_noi(self):
        for sp in NEW:
            with self.subTest(sp):
                self.assertIn(sp, script_gen.SPORTS)
                self.assertIn(sp, hot_news.Q)
                self.assertTrue(all((extras.__file__ and fields.BGM[sp], *(fields.TAGS[lg][sp] for lg in fields.TAGS))))
                ids = JS[JS.index("const SPORT_IDS"):].split("];")[0]
                self.assertIn(f"'{sp}'", ids)
                self.assertIn(f"{sp}: [", JS[JS.index("const TAG_SPORT"):].split("};")[0])
                self.assertIn(sp, [c.get("sp") for c in CHIPS])
                self.assertEqual("story" in str(script_gen.STORY_TYPES_BY_SPORT.get(sp) and "story"), sp != "lottery")

    def test_viet_content(self):
        for sp in NEW:
            for lang in ("ja", "ko"):
                with self.subTest(sp=sp, lang=lang), mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
                    script_gen.generate(make(0, sport=sp, lang=lang, genre="biography")["id"], log)
                    q = a.call_args_list[0].args[1]
                    self.assertIn(fields.NEW_FIELDS[sp]["rule"].split("\n")[0], q)
                    self.assertNotIn("{country}", q)

    def test_nut_dung_goi_y_rieng(self):
        head = {k: v[1].strip().split("\n")[0] for k, v in fields.IDEA_HINTS.items()}
        for c in CHIPS:
            if c.get("sp") not in NEW:
                continue
            for lang in c["t"].split():
                n = c.get("n-ko") if lang == "ko" and c.get("n-ko") else c["n"]
                with self.subTest(sp=c["sp"], lang=lang), mock.patch.object(extras, "ask", return_value="[]") as a:
                    extras.suggest_ideas(lang, n, genre=c.get("g", "any"), story=c.get("story", "any"))
                    q = a.call_args.args[0]
                    self.assertIn(head[c["sp"]], q)
                    self.assertEqual([k for k in head if head[k] in q], [c["sp"]])
                    for other in ("主役は日本人だけ", "主役は韓国人だけ", "大相撲の企画", "世界中のボクシング"):
                        self.assertNotIn(other, q)

    def test_nut_cu_khong_doi_goi_y(self):
        for c in CHIPS:
            if c.get("sp") in ("tycoon", "showa_star", "country", "train_car", "jp_tech", "showa_life"):
                low = c["n"].lower()
                got = next((k for k, (w, _) in fields.IDEA_HINTS.items() if any(x in low for x in w)), None)
                self.assertNotIn(got, NEW, c["n"][:40])

    def test_ai_ghi_khac_thi_gan_dung_ngach(self):
        ideas = [{"title": "十四歳の弟子が師匠に勝った日", "sport": "other"}, {"title": "棋士をやめて歌手になった男", "sport": "celeb"}]
        with mock.patch.object(extras, "ask", return_value=json.dumps(ideas, ensure_ascii=False)):
            self.assertEqual([x["sport"] for x in extras.suggest_ideas("ko", "바둑")], ["shogi", "celeb"])
        with mock.patch.object(extras, "ask", return_value=json.dumps([{"title": "水泳の話、最後の1秒", "sport": "other"}], ensure_ascii=False)):
            self.assertEqual([x["sport"] for x in extras.suggest_ideas("ja", "スポーツ全般")], ["other"])

    def test_khong_co_bac(self):
        for sp in ("keirin", "lottery"):
            self.assertRegex(fields.NEW_FIELDS[sp]["rule"], "すすめ")
