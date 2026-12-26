"""⚡ Đã bỏ toàn bộ ý tưởng "sự cố / kịch tính trên sân": không còn nút, không gợi ý, AI vẫn đưa thì lọc bỏ."""
import json
import re
from pathlib import Path
from unittest import mock

from app import claude_cli, extras, hot_news, main

from .helpers import Case

STATIC = Path(main.__file__).parent / "static"
IDEAS = [{"title": "誤審に泣いた男の復讐", "subject": "A選手", "sport": "soccer", "story_type": "incident"},
         {"title": "母への仕送りを続けた十年", "subject": "B選手", "sport": "soccer", "story_type": "money"}]


class NoIncident(Case):
    def q(self, fn, data, mod=extras):
        with mock.patch.object(mod, "ask", return_value=json.dumps(data, ensure_ascii=False)) as a, \
                mock.patch.object(extras, "used_material", return_value=([], [])), \
                mock.patch.object(extras, "told_stories", return_value=[]):
            return fn(), a.call_args_list[0].args[0]

    def test_khong_con_nut(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('data-story="incident"', html)
        self.assertNotIn('<option value="incident">', html)
        self.assertNotIn("⚡ Sự cố & trọng tài", (STATIC / "app.js").read_text(encoding="utf-8"))

    def test_goi_y_y_tuong(self):
        for story in ("any", "incident", "money"):           # mẫu / ngách cũ còn lưu kiểu ⚡ → vẫn chạy, ra kiểu khác
            with self.subTest(story):
                extras._save_history([])
                info = {}
                r, q = self.q(lambda: extras.suggest_ideas("ja", "サッカー", count=1, story=story, info=info), IDEAS)
                self.assertEqual([x["subject"] for x in r], ["B選手"])
                self.assertIn("今回は扱わない型", q)
                self.assertNotIn("企画はすべて「試合中の事件", q)
                self.assertNotIn("その2: 試合中の事件", q)

    def test_nguon_khac(self):
        art = {"articles": [{"title": "記事", "url": "https://a.example/1", "ideas": IDEAS}]}
        for fn, data, get in ((lambda: extras.trending_ideas("ja", "soccer"), {"ideas": IDEAS}, lambda r: r["ideas"]),
                              (lambda: extras.calendar_ideas("ja", "soccer"), {"ideas": IDEAS}, lambda r: r["ideas"]),
                              (lambda: extras.article_ideas("ja", "soccer"), art, lambda r: r["articles"][0]["ideas"])):
            r, q = self.q(fn, data)
            self.assertEqual([x["subject"] for x in get(r)], ["B選手"])
            self.assertIn("今回は扱わない型", q)
        r, q = self.q(lambda: hot_news.hot_ideas("ja", "soccer", {"items": []}), {"worth": True, "ideas": IDEAS}, claude_cli)
        self.assertEqual([x["subject"] for x in r["ideas"]], ["B選手"])
        self.assertIn("今回は扱わない型", q)
