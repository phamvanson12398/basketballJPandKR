"""🥊 Boxing tiếng Nhật / Hàn: lấy chuyện khắp thế giới; môn khác và nước khác giữ nguyên."""
import json
from unittest import mock

from app import claude_cli, extras, hot_news, script_gen

from .helpers import Case, log, make
from .test_content import SCRIPT

RULE = "世界中のボクシングの話を対象にする"
IDEAS = [{"title": "チャベスの逆転", "subject": "Chavez", "sport": "boxing"}]


class World(Case):
    def q(self, fn, data=None, mod=extras):
        with mock.patch.object(mod, "ask", return_value=json.dumps(data or {"ideas": IDEAS}, ensure_ascii=False)) as a, \
                mock.patch.object(extras, "used_material", return_value=([], [])), \
                mock.patch.object(extras, "told_stories", return_value=[]):
            self.assertTrue(fn())
            return a.call_args.args[0]

    def test_moi_nguon_y_tuong(self):
        art = {"articles": [{"title": "記事", "url": "https://a.example/1", "ideas": IDEAS}]}
        for lang, home in (("ja", "日本人選手だけに絞らない"), ("ko", "韓国人選手だけに絞らない")):
            for story in ("any", "money", "spend", "incident"):
                q = self.q(lambda: extras.suggest_ideas(lang, "Boxing Nhật Bản và Hàn Quốc", story=story))
                self.assertIn(RULE, q)
                self.assertIn(home, q)
            for q in (self.q(lambda: extras.trending_ideas(lang, "boxing")), self.q(lambda: extras.calendar_ideas(lang, "boxing")),
                      self.q(lambda: extras.article_ideas(lang, "boxing"), art),
                      self.q(lambda: hot_news.hot_ideas(lang, "boxing", {"items": []}), {"worth": True, "ideas": IDEAS}, claude_cli)):
                self.assertIn(home, q)

    def test_cho_khac_giu_nguyen(self):
        for lang, niche in (("de", "Boxen: Quyền anh Đức"), ("en", "boxing"), ("ja", "サッカー"), ("ko", "야구")):
            self.assertNotIn(RULE, self.q(lambda: extras.suggest_ideas(lang, niche)))
        self.assertNotIn(RULE, self.q(lambda: extras.trending_ideas("ja", "soccer")))

    def test_viet_content(self):
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT, ensure_ascii=False)) as a:
            script_gen.generate(make(0, sport="boxing")["id"], log)
        self.assertIn("日本・韓国の選手に限らない", a.call_args_list[0].args[1])
