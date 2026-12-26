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
        with mock.patch.object(script_gen, "ask_writer", return_value=json.dumps(SCRIPT["scenes"], ensure_ascii=False)), \
                mock.patch.object(script_gen, "fact_check"):
            try:
                script_gen.generate(p["id"], lambda *a, **k: None)
            except AttributeError as e:
                self.fail(f"vẫn lỗi: {e}")
            except Exception:  # noqa: BLE001 – bước sau (ảnh, kiểm tra…) có thể báo lỗi khác trong môi trường test; không phải lỗi 'list'
                pass


class CliOutput(Case):
    """Claude CLI các bản khác nhau trả kết quả `--output-format json` khác nhau."""
    def test_cac_kieu(self):
        ok = '{"title": "t"}'
        self.assertEqual(claude_cli.cli_result(json.dumps({"type": "result", "result": ok})), ok)
        ev = [{"type": "system", "subtype": "init"}, {"type": "assistant", "message": {"content": [{"type": "text", "text": "x"}]}},
              {"type": "result", "result": ok, "is_error": False}]
        self.assertEqual(claude_cli.cli_result(json.dumps(ev)), ok)                              # danh sách sự kiện
        self.assertEqual(claude_cli.cli_result("\n".join(json.dumps(e) for e in ev)), ok)        # mỗi dòng 1 sự kiện
        self.assertEqual(claude_cli.cli_result(json.dumps(ev[:2])), "x")                         # không có result
        self.assertEqual(claude_cli.cli_result("chữ thường"), "chữ thường")
        with self.assertRaises(RuntimeError):
            claude_cli.cli_result(json.dumps([{"type": "result", "is_error": True, "result": "Credit balance is too low"}]))


class AskAgain(Case):
    def test_khong_co_json_thi_hoi_lai(self):
        ans = ["[検索中] 調べた結果をまとめます…", json.dumps(SCRIPT, ensure_ascii=False)]
        asker = mock.Mock(side_effect=ans)
        logs = []
        self.assertEqual(claude_cli.ask_writer_json({}, "P", logs.append, asker=asker), SCRIPT)
        self.assertEqual(asker.call_count, 2)
        self.assertIn("JSONだけ", asker.call_args_list[1].args[1])
        self.assertTrue(any("hỏi lại" in m for m in logs))

    def test_van_hong_thi_bao_ro_ai_tra_loi_gi(self):
        asker = mock.Mock(side_effect=["[Request interrupted] không có JSON", "[vẫn không có]"])
        with mock.patch.object(claude_cli, "ask", return_value="[vẫn hỏng]"):
            with self.assertRaises(ValueError) as e:
                claude_cli.ask_writer_json({}, "P", None, asker=asker)
        self.assertIn("AI trả lời: “[vẫn không có]”", str(e.exception))
        self.assertIn("library/_ai_loi/", str(e.exception))
