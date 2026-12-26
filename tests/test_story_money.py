"""💴 tiền & gia đình không được lẫn sang 💸 chịu chơi."""
import json
import re
from pathlib import Path
from unittest import mock

from app import extras, main, script_gen

from .helpers import Case

HTML = (Path(main.__file__).parent / "static/index.html").read_text(encoding="utf-8")
KIND = {"💴": "money", "💸": "spend"}      # ⚡ sự cố đã bỏ khỏi gợi ý ý tưởng


class Money(Case):
    def test_nut_nao_cung_chon_dung_kieu(self):
        n = 0
        for attrs, label in re.findall(r"<a (data-t=[^>]+)>([^<]+)</a>", HTML):
            if label[0] in KIND and 'data-sp="sumo"' not in attrs:
                n += 1
                self.assertIn(f'data-story="{KIND[label[0]]}"', attrs, label)
        self.assertGreater(n, 6)
        chip = next(a for a, t in re.findall(r"<a (data-t=[^>]+)>([^<]+)</a>", HTML) if t.startswith("💴 Bóng chày"))
        self.assertIn('data-t="ja ko"', chip)
        self.assertIn("data-n-ko=", chip)

    def ask(self, story, ideas):
        with mock.patch.object(extras, "ask", return_value=json.dumps(ideas, ensure_ascii=False)) as a:
            return extras.suggest_ideas("ja", "野球", story=story), a.call_args.args[0]

    def test_goi_y(self):
        ideas = [{"title": "高級車12台を一括購入した男", "sport": "baseball", "subject": "A選手", "story_type": "spend"},
                 {"title": "契約金を父の借金に消した夜", "sport": "baseball", "subject": "B選手", "story_type": "zatsugaku"},
                 {"title": "母への仕送りを続けた十年", "sport": "baseball", "subject": "C選手"}]
        r, q = self.ask("money", ideas)
        self.assertEqual([(x["subject"], x["story_type"]) for x in r], [("B選手", "money"), ("C選手", "money")])
        self.assertIn("別の型なので1本も入れない", q)
        self.assertNotIn("高級車〇台を一括購入", q)
        extras._save_history([])
        r, q = self.ask("spend", ideas)
        self.assertEqual({x["story_type"] for x in r}, {"spend"})
        self.assertIn("豪快すぎるお金の使い方", q)
        extras._save_history([])
        self.assertEqual([x.get("story_type") for x in self.ask("any", ideas)[0]], ["spend", "zatsugaku", None])

    def test_gia_dinh_va_luong_thuong(self):
        ideas = [{"title": "母が隠していた督促状の話", "sport": "baseball", "subject": "B選手"}]
        fam, sal = "企画はすべて「家族の話」", "日本シリーズの分配金"
        for story, has, no in (("family", fam, sal), ("salary", sal, fam), ("money", "6割以上は", fam)):
            extras._save_history([])
            r, q = self.ask(story, ideas)
            self.assertEqual([x["story_type"] for x in r], ["money"])
            self.assertIn(has, q)
            self.assertNotIn(no, q)
        for st in ("family", "salary"):
            a = next(a for a, t in re.findall(r"<a (data-t=[^>]+)>([^<]+)</a>", HTML) if f'data-story="{st}"' in a)
            self.assertIn('data-t="ja ko"', a)
            self.assertIn("cầu thủ Hàn", a)
            self.assertIn(f'<option value="{st}">', HTML)
        with mock.patch.object(extras, "ask", return_value="[]") as a:                  # sumo có kiểu riêng
            extras.suggest_ideas("ja", "大相撲", story="family")
        self.assertNotIn(fam, a.call_args.args[0])

    def test_tu_dong_doan_kieu(self):
        for t, k in (("総額20億円の契約を断り、父のそばに残った男", "money"), ("両親に豪邸を建てた日", "money"), ("高級車12台を一括購入した男", "spend"),
                     ("父も驚いた散財、1晩で3000万円", "spend"), ("年俸5億円から破産", "spend"), ("母への仕送り", "money")):
            self.assertEqual(script_gen.story_type({"sport": "baseball", "title": t}), k, t)

    def test_luat_viet(self):
        self.assertNotIn("大盤振る舞い", script_gen.TYPE_RULES["money"])
        self.assertIn("大盤振る舞い", script_gen.TYPE_RULES["spend"])
