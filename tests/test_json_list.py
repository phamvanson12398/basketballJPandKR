"""Bước 1 lỗi "'list' object has no attribute 'get'": AI viết chữ có [1] / [nguồn](link) trước JSON, hoặc trả về danh sách cảnh."""
import json
from unittest import mock

from app import claude_cli, script_gen

from .helpers import Case, make

SCRIPT = {"title": "タイトル", "scenes": [{"chunks": ["一行目"], "tts": "いちぎょうめ", "who": "A"}]}


class JsonList(Case):
    def test_doc_dung_khoi(self):
        with mock.patch.object(claude_cli, "ask", side_effect=AssertionError("không được hỏi lại AI")):
            for t in ("調べました [1][2]。\n" + json.dumps(SCRIPT, ensure_ascii=False),
                      "出典: [Yahoo](https://x.example)\n```json\n" + json.dumps(SCRIPT, ensure_ascii=False) + "\n```\n以上 [3]"):
                self.assertEqual(claude_cli.extract_json(t), SCRIPT)
            ideas = [{"title": "a"}, {"title": "b"}]
            self.assertEqual(claude_cli.extract_json("案 [1]: " + json.dumps(ideas)), ideas)

    def test_as_dict(self):
        self.assertEqual(claude_cli.as_dict(SCRIPT["scenes"]), {"scenes": SCRIPT["scenes"]})
        self.assertEqual(claude_cli.as_dict([SCRIPT]), SCRIPT)
        self.assertEqual(claude_cli.as_dict(None), {})

    def test_buoc_1_ai_tra_ve_danh_sach(self):
        p = make(title="", scenes=[])
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT["scenes"], ensure_ascii=False)):
            try:
                script_gen.generate(p["id"], lambda *a, **k: None)
            except AttributeError as e:
                self.fail(f"vẫn lỗi: {e}")
            except Exception:  # noqa: BLE001 – bước sau (ảnh, kiểm tra…) có thể báo lỗi khác trong môi trường test; không phải lỗi 'list'
                pass
