"""📺 Chế độ YouTube video dài: gợi ý ý tưởng bóng đá, viết theo chương, dữ liệu hình, dựng 16:9, thumbnail, mô tả."""
import json
import shutil
import subprocess
import unittest
from unittest import mock

import numpy as np
import soundfile as sf
from PIL import Image

from app import config as C
from app import platforms as PFM
from app import project as P
from app import youtube as YT

from . import REAL_FONTS
from .helpers import log

OUTLINE = {
    "title": "Vì Sao Leicester Vô Địch Ngoại Hạng Anh?", "subject": "Leicester City", "question": "Làm sao đội suýt xuống hạng lại vô địch?",
    "answer": "Không phải phép màu mà là một hệ thống.", "thumb": {"line1": "KHÔNG AI", "line2": "TIN NỔI", "who": "Jamie Vardy"},
    "chapters": [{"title": "Mở đầu: Đêm Stamford Bridge", "goal": "kể như phim", "facts": ["2-2 ngày 2/5/2016"]},
                 {"title": "Chương 1: Tỉ lệ 5000 ăn 1", "goal": "nhà cái", "facts": []},
                 {"title": "Kết: Đáp án", "goal": "trả lời", "facts": []}],
    "facts": [{"fact": "Leicester vô địch 2015/16", "source": "https://www.premierleague.com"}],
    "choice": {"a": "Phép màu", "b": "Hệ thống"}, "description": "Câu chuyện Leicester 2016.", "tags": ["Leicester", "Ngoại hạng Anh"]}
CH0 = {"scenes": [
    {"text": "Sân Stamford Bridge, phút 83, Hazard cứa lòng.", "tts": "Sân Stamford Bridge, phút tám mươi ba.",
     "visual": {"type": "replay", "home": "Chelsea", "away": "Tottenham", "score_before": "1-2", "score_after": "2-2", "minute": "83'",
                "scorer": "Hazard", "side": "left", "finish": "shot"}},
    {"text": "Làm sao một đội suýt xuống hạng lại vô địch?", "visual": {"type": "question", "line1": "Làm sao một đội suýt xuống hạng", "line2": "lại vô địch?"}}]}
CH1 = {"scenes": [
    {"text": "Chương 1. Tỉ lệ năm nghìn ăn một.", "visual": {"type": "chapter", "n": 1, "title": "Tỉ lệ 5000:1"}},
    {"text": "Nhà cái cho tỉ lệ 5000 ăn 1.", "tts": "năm nghìn ăn một", "visual": {"type": "counter", "value": "5000:1", "label": "Tỉ lệ"}},
    {"text": "Vardy chạy vào khoảng trống sau lưng.", "visual": {"type": "board", "label": "Khoảng trống", "players": [
        {"name": "Jamie Vardy", "team": "a", "x": 50, "y": 70, "hl": True, "to": [50, 20]}, {"team": "b", "x": 40, "y": 40}],
        "arrows": [{"from": [20, 90], "to": [48, 22], "kind": "pass"}], "zone": {"x0": 20, "y0": 5, "x1": 80, "y1": 35, "label": "trống"}}},
    {"text": "Ảnh Ranieri.", "visual": {"type": "photo", "query": "Ranieri Leicester 2016", "label": "Claudio Ranieri", "old": True}},
    {"text": "Sai kiểu hình", "visual": {"type": "laser"}}]}
CH2 = {"scenes": [
    {"text": "Anh em chọn gì?", "visual": {"type": "choice", "a": "Phép màu", "b": "Hệ thống"}},
    {"text": "Hẹn gặp lại.", "visual": {"type": "versus", "title": "Hai người", "a": {"name": "Jamie Vardy"}, "b": {"name": "Riyad Mahrez"}}}]}


class YT_Base(unittest.TestCase):
    def setUp(self):
        for f in REAL_FONTS.glob("*.[ot]tf"):
            if not (C.FONTS / f.name).exists():
                shutil.copy(f, C.FONTS / f.name)


class CleanVisual(unittest.TestCase):
    def test_kieu_hinh(self):
        self.assertIsNone(YT.clean_visual({"type": "laser"}))
        self.assertIsNone(YT.clean_visual("không phải json"))
        self.assertIsNone(YT.clean_visual({"type": "replay", "score_after": "hai-hai"}))
        r = YT.clean_visual({"type": "replay", "score_after": "2 - 2", "side": "giua", "finish": "lob"})
        self.assertEqual((r["score_after"], r["side"], r["finish"]), ("2-2", "right", "shot"))
        b = YT.clean_visual({"type": "board", "players": [{"x": 150, "y": -5, "team": "b", "name": "A" * 50}]})
        self.assertEqual((b["players"][0]["x"], b["players"][0]["y"], len(b["players"][0]["name"])), (100, 0, 20))
        self.assertIsNone(YT.clean_visual({"type": "bars", "items": [{"label": "a", "value": "x"}]}))
        self.assertEqual(YT.clean_visual('{"type":"streak","n":20}')["n"], 16)

    def test_ten_can_mat_that(self):
        sc = [{"visual": YT.clean_visual(v["visual"])} for v in CH1["scenes"] + CH2["scenes"] if YT.clean_visual(v["visual"])]
        self.assertEqual(YT.face_names(sc), ["Jamie Vardy", "Riyad Mahrez"])


class Platform(unittest.TestCase):
    def test_youtube_tieng_viet(self):
        self.assertIn("youtube", PFM.PLATFORMS)
        p = YT.create({"title": "Vì sao Ronaldo vẫn ghi bàn?", "minutes": 8})
        self.assertEqual((p["platform"], p["lang"], p["sport"], p["duration"]), ("youtube", "vi", "soccer", 480))
        self.assertFalse(p["voice"]["auto_speed"])
        self.assertEqual(YT.stage(p), "write")
        from app.main import news_regions
        self.assertNotIn("vi", [x["id"] for x in news_regions()["langs"]])


class Ideas(unittest.TestCase):
    def test_goi_y_khong_lap(self):
        ans = {"ideas": [{"title": "Mbappé Càng Bị Chê Càng Ghi Bàn?", "subject": "Mbappé", "thumb": {"line1": "không ai", "line2": "cản nổi"},
                          "chapters": ["Mở đầu", "Chương 1"]},
                         {"title": "Mbappé Càng Bị Chê Càng Ghi Bàn!", "subject": "Mbappé"},
                         {"title": "Flick Biến Barca Thành Cỗ Máy Pressing Ra Sao?", "subject": "Hansi Flick"}]}
        with mock.patch("app.claude_cli.ask_writer", return_value=json.dumps(ans)) as m:
            out = YT.suggest_ideas(5, "về La Liga")
        self.assertIn("CHỈ BÓNG ĐÁ", m.call_args[0][1])
        self.assertIn("về La Liga", m.call_args[0][1])
        self.assertEqual([x["subject"] for x in out], ["Mbappé", "Hansi Flick"])
        self.assertEqual(out[0]["thumb"]["line1"], "KHÔNG AI")
        with mock.patch("app.claude_cli.ask_writer", return_value=json.dumps(ans)) as m:
            again = YT.suggest_ideas(5)
        self.assertIn("Flick Biến Barca", m.call_args[0][1])          # đã gợi ý → dặn AI tránh
        self.assertEqual(again, [])


class Pipeline(YT_Base):
    def _fake_synth(self, pid, log, only=None):
        def apply(pp):
            for s in pp["scenes"]:
                f = P.pdir(pid) / "audio" / f"{s['id']}.wav"
                f.parent.mkdir(parents=True, exist_ok=True)
                sf.write(str(f), np.zeros(int(24000 * 0.4), dtype="float32"), 24000)
                s.update(audio=f"audio/{s['id']}.wav", duration=0.4, audio_stale=False)
        P.update(pid, apply)

    def _fake_search(self, query, log=None, **k):
        return [{"url": f"http://x/{abs(hash(query)) % 999}.jpg", "page": ""}]

    def _fake_download(self, url, dest, loose=False, min_size=(0, 0), page=""):
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1200, 800), (90, 120, 160)).save(dest)
        return True

    def test_lam_het(self):
        p = YT.create({"idea": {"title": "Leicester 2016", "subject": "Leicester", "thumb": {"line1": "A", "line2": "B", "who": "Vardy"}},
                       "minutes": 4, "channel": "KÊNH THỬ"})
        P.update(p["id"], lambda pp: pp["yt"].update(fps=6, workers=1))
        answers = [OUTLINE, CH0, CH1, CH2]
        with mock.patch("app.claude_cli.ask_writer_json", side_effect=answers) as m:
            YT.write(p["id"], log)
        prompts = [c.args[1] for c in m.call_args_list]
        self.assertIn("Hazard", json.dumps(CH0))
        self.assertIn("MỞ ĐẦU", prompts[1])
        self.assertNotIn('"type":"chapter"', "".join(prompts))
        self.assertIn("NỐI TIẾP", prompts[2])                        # đoạn sau viết nối câu cuối đoạn trước
        self.assertIn("lại vô địch?", prompts[2])
        self.assertIn("Phép màu", prompts[3])                       # hỏi A/B (bật mặc định)
        p = P.load(p["id"])
        self.assertEqual(len(p["scenes"]), 9)
        self.assertEqual(p["scenes"][6]["visual"]["type"], "photo")   # kiểu hình sai → ảnh
        self.assertEqual(p["scenes"][2]["visual"]["type"], "photo")   # không chia chương: thẻ chương → ảnh
        self.assertEqual(p["scenes"][2]["text"], "Tỉ lệ năm nghìn ăn một.")   # bỏ chữ "Chương 1." trong lời đọc
        self.assertFalse(any("chương" in s["text"].lower() for s in p["scenes"]))
        self.assertEqual(p["scenes"][0]["chunks"], [p["scenes"][0]["text"]])
        self.assertEqual(p["title"], OUTLINE["title"])
        self.assertEqual(YT.stage(p), "voice")
        with mock.patch("app.tts.synth", side_effect=self._fake_synth), \
                mock.patch("app.media.search_images", side_effect=self._fake_search), \
                mock.patch("app.media.download_image", side_effect=self._fake_download), \
                mock.patch("app.youtube._faces", return_value=[(500, 250, 160, 180, 0.9)]):
            YT.run(p["id"], log, "all")
        p = P.load(p["id"])
        self.assertEqual(YT.stage(p), "done")
        base = P.pdir(p["id"])
        self.assertTrue((base / "faces" / "jamie-vardy.png").exists())
        self.assertTrue(p["scenes"][5]["items"])
        out = base / p["output"]
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration",
                            "-of", "json", str(out)], capture_output=True, text=True)
        info = json.loads(r.stdout)
        self.assertEqual({s["codec_type"] for s in info["streams"]}, {"video", "audio"})
        v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
        self.assertEqual((v["width"], v["height"]), (1920, 1080))
        self.assertAlmostEqual(float(info["format"]["duration"]), sum(YT.timeline(p)), delta=0.5)
        th = Image.open(base / "render" / "thumbnail.jpg")
        self.assertEqual(th.size, (1280, 720))
        d = (base / "render" / "description.txt").read_text(encoding="utf-8")
        self.assertNotIn("0:00", d)                                   # không mốc chương
        self.assertIn("#NgoạihạngAnh", d)
        self.assertIn("Bình luận A hoặc B", d)

    def test_tat_hoi_ab(self):
        p = YT.create({"title": "Test", "minutes": 4, "ab": False})
        with mock.patch("app.claude_cli.ask_writer_json", side_effect=[OUTLINE, CH0, CH1, CH2]) as m:
            YT.write(p["id"], log)
        self.assertIn("Không hỏi người xem chọn A/B", m.call_args_list[3].args[1])

    def test_ve_moi_kieu_hinh(self):
        for v in [x["visual"] for x in CH0["scenes"] + CH1["scenes"] + CH2["scenes"]] + [
                {"type": "bars", "title": "Hai nửa", "items": [{"label": "Trước 30", "value": "463"}, {"label": "Sau 30", "value": "529"}]},
                {"type": "streak", "n": 5, "total": 6, "label": "5/6"},
                {"type": "ladder", "title": "Leo", "steps": [{"label": "Sporting", "sub": "2002"}, {"label": "MU", "sub": "2003"}]},
                {"type": "quote", "text": "Chúng tôi không mơ.", "who": "Claudio Ranieri"},
                {"type": "photo", "query": "x", "big": "992", "big_label": "bàn thắng"}]:
            if v["type"] == "chapter":
                self.assertIsNone(YT.clean_visual(v))
            v = YT.clean_visual(v)
            if not v:
                continue
            pa = YT.Painter({"id": "s1", "visual": v}, 3.0, {"channel": "KÊNH", "sub": "Phụ đề tiếng Việt có dấu", "faces": {}})
            for t in (0, 1.5, 2.9):
                im = pa.frame(t)
                self.assertEqual(im.size, (1920, 1080), v["type"])

    def test_song_song(self):
        """Dựng song song bằng tiến trình con (python -m app.youtube --part)."""
        p = YT.create({"title": "Song song", "minutes": 4})
        sc = [{"id": f"s{i:03d}", "text": "Câu thử.", "chunks": ["Câu thử."], "chapter": 0, "visual": YT.clean_visual(v)}
              for i, v in enumerate([CH0["scenes"][1]["visual"], CH1["scenes"][1]["visual"], CH1["scenes"][0]["visual"]])]

        def apply(pp):
            pp["scenes"] = sc
            pp["yt"].update(fps=5, workers=3)
        P.update(p["id"], apply)
        self._fake_synth(p["id"], log)
        YT.render(p["id"], log)
        self.assertTrue((P.pdir(p["id"]) / "render" / "youtube.mp4").stat().st_size > 1000)


class Voice(unittest.TestCase):
    def test_chon_va_doi_giong(self):
        from app.main import yt_save, yt_settings_put
        (C.VOICES / "nam_bac.wav").write_bytes(b"RIFF0000")
        yt_settings_put({"yt_voice": {"mode": "clone", "voice": "nam_bac", "speed": 1.1}})
        p = YT.create({"title": "Giọng"})
        self.assertEqual((p["voice"]["mode"], p["voice"]["voice"], p["voice"]["speed"], p["voice"]["auto_speed"]), ("clone", "nam_bac", 1.1, False))
        p = YT.create({"title": "Giọng 2", "voice": {"mode": "design", "instruct": "female, young adult, high pitch", "speed": 3}})
        self.assertEqual((p["voice"]["mode"], p["voice"]["instruct"], p["voice"]["speed"]), ("design", "female, young adult, high pitch", 1.3))
        P.update(p["id"], lambda pp: pp.update(scenes=[{"id": "s001", "text": "a", "chunks": ["a"], "audio": "audio/s001.wav", "visual": {"type": "question", "line1": "a"}}],
                                                 output="render/youtube.mp4"))
        q = yt_save(p["id"], {"voice": {"mode": "clone", "voice": "nam_bac"}})
        self.assertTrue(q["scenes"][0]["audio_stale"])                  # đổi giọng → đọc lại
        self.assertEqual((q["output"], YT.stage(q)), ("", "voice"))
        (C.VOICES / "nam_bac.wav").unlink()
        self.assertEqual(YT.create({"title": "Giọng 3"})["voice"]["mode"], "design")   # giọng mẫu đã xóa → mô tả giọng
        yt_settings_put({"yt_voice": {}})


class RereadOne(unittest.TestCase):
    def test_sua_va_doc_lai_1_cau(self):
        from app.main import yt_save
        p = YT.create({"title": "Đọc lại"})
        P.update(p["id"], lambda pp: pp.update(output="render/youtube.mp4", scenes=[
            {"id": f"s00{i}", "text": f"Câu {i}.", "tts": f"Câu {i}.", "chunks": [f"Câu {i}."], "audio": f"audio/s00{i}.wav", "duration": 1.0,
             "visual": {"type": "question", "line1": "a"}} for i in (1, 2)]))
        q = yt_save(p["id"], {"scenes": [{"id": "s002", "text": "Câu hai đã sửa.", "tts": "Câu 2."}]})
        self.assertEqual((q["scenes"][1]["tts"], q["scenes"][1]["chunks"]), ("Câu hai đã sửa.", ["Câu hai đã sửa."]))   # máy đọc theo lời mới
        self.assertTrue(q["scenes"][1]["audio_stale"])
        self.assertNotIn("audio_stale", q["scenes"][0])
        q = yt_save(p["id"], {"scenes": [{"id": "s002", "text": "Câu hai đã sửa.", "tts": "câu hai, đọc thế này"}]})
        self.assertEqual(q["scenes"][1]["tts"], "câu hai, đọc thế này")
        seen = {}
        with mock.patch("app.tts.synth", side_effect=lambda pid, log, only=None: seen.setdefault("only", only)):
            YT.reread(p["id"], log, ["s002"])
        self.assertEqual(seen["only"], ["s002"])                         # chỉ đọc đúng câu đó
        self.assertEqual(P.load(p["id"])["output"], "")                  # cần dựng lại video


class Reading(unittest.TestCase):
    def test_cach_doc_ten_rieng(self):
        from app import languages as LG
        from app.main import yt_reading_put
        self.assertEqual(LG.fix_reading("vi", "Barca thắng, barça vui"), "Bát xa thắng, Bát xa vui")
        self.assertEqual(LG.fix_reading("vi", "Barcelona"), "Barcelona")          # không đổi giữa chữ
        self.assertEqual(LG.fix_reading("ja", "Barca"), "Barca")                  # chỉ tiếng Việt
        yt_reading_put({"items": {"Barca": "Bác-xa", "Flick": "Phờ-lích", " ": "x"}})
        self.assertEqual(LG.fix_reading("vi", "Barca của Flick"), "Bác xa của Phờ lích")
        self.assertEqual(LG.fix_reading("vi", "Chelsea"), "Chelsea")              # bạn xóa khỏi bảng → đọc như chữ viết
        C.save_settings({"vi_reading": None})


class Pause(unittest.TestCase):
    def test_nghi_theo_dau_cau(self):
        q = {"type": "question", "line1": "a"}
        sc = [{"text": "Tỉ lệ là…", "chapter": 0}, {"text": "năm nghìn ăn một.", "chapter": 0}, {"text": "Nhưng khoan,", "chapter": 0},
              {"text": "vì sao?", "chapter": 0}, {"text": "Ý mới.", "chapter": 1}, {"text": "Câu hỏi lớn", "chapter": 1, "visual": q},
              {"text": "Tự đặt.", "chapter": 1, "pause": 1.2}, {"text": "Hết.", "chapter": 1}]
        got = [YT.pause_after(sc, i) for i in range(len(sc))]
        self.assertEqual(got, [0.85, 0.45, 0.18, 1.15, 0.75, 0.6, 1.2, 1.0])
        p = {"scenes": [dict(x, duration=2.0) for x in sc[:2]], "yt": {"fps": 20}}
        self.assertEqual(YT.timeline(p), [2.85, 3.0])

    def test_luu_nghi(self):
        from app.main import yt_save
        p = YT.create({"title": "Nghỉ"})
        P.update(p["id"], lambda pp: pp.update(output="render/youtube.mp4", scenes=[{"id": "s001", "text": "a.", "chunks": ["a."], "visual": {"type": "question", "line1": "a"}}]))
        q = yt_save(p["id"], {"scenes": [{"id": "s001", "pause": "0.9"}]})
        self.assertEqual((q["scenes"][0]["pause"], q["output"]), (0.9, ""))
        q = yt_save(p["id"], {"scenes": [{"id": "s001", "pause": ""}]})
        self.assertNotIn("pause", q["scenes"][0])                         # trống = tự động


class FullWords(unittest.TestCase):
    def test_khong_viet_tat(self):
        from app import languages as LG
        self.assertEqual(LG.expand_abbr("HLV Flick đưa CLB lên đầu BXH."), "Huấn luyện viên Flick đưa câu lạc bộ lên đầu bảng xếp hạng.")
        self.assertEqual(LG.expand_abbr("MU ko thắng đc"), "Manchester United không thắng được")
        self.assertEqual(LG.expand_abbr("Samuel ở Mumbai"), "Samuel ở Mumbai")           # không đụng giữa chữ
        self.assertIn("huấn luyện viên", LG.fix_reading("vi", "Ông là HLV giỏi"))       # câu tự sửa vẫn đọc đủ

    def test_prompt_noi_du(self):
        self.assertIn("NÓI ĐỦ, TRÒN VÀNH RÕ CHỮ", YT.STYLE)
        self.assertNotIn("Và rồi… Vardy.\");", YT.STYLE)
        p = YT.create({"title": "Đủ"})
        ch = {"scenes": [{"text": "HLV Ranieri ko tin.", "tts": "HLV Ranieri ko tin.", "visual": {"type": "question", "line1": "a"}}]}
        with mock.patch("app.claude_cli.ask_writer_json", side_effect=[OUTLINE, ch, ch, ch]):
            YT.write(p["id"], log)
        sc = P.load(p["id"])["scenes"][0]
        self.assertEqual((sc["text"], sc["tts"]), ("Huấn luyện viên Ranieri không tin.", "Huấn luyện viên Ranieri không tin."))


class ThumbText(unittest.TestCase):
    def test_quy_tac_va_phuong_an(self):
        self.assertIn("CUỐN HÚT + DỄ HIỂU", YT.THUMB_RULE)
        self.assertIn("KHÔNG THỂ TIN", YT.THUMB_RULE)                       # chữ mơ hồ phải tránh
        p = YT.create({"title": "Thumb"})
        ol = dict(OUTLINE, thumb={"line1": "5000 ăn 1", "line2": "vẫn vô địch", "who": "Vardy"},
                  thumb_options=[{"line1": "5000 ĂN 1", "line2": "VẪN VÔ ĐỊCH"}, {"line1": "hlv bị chê", "line2": "thành huyền thoại"}])
        with mock.patch("app.claude_cli.ask_writer_json", side_effect=[ol, CH0, CH1, CH2]) as m:
            YT.write(p["id"], log)
        self.assertIn("3 PHƯƠNG ÁN chữ thumbnail", m.call_args_list[0].args[1])
        self.assertIn("CUỐN HÚT + DỄ HIỂU", m.call_args_list[0].args[1])
        o = P.load(p["id"])["yt"]["outline"]
        self.assertEqual((o["thumb"]["line1"], o["thumb"]["line2"]), ("5000 ĂN 1", "VẪN VÔ ĐỊCH"))
        self.assertEqual(o["thumb_options"], [{"line1": "5000 ĂN 1", "line2": "VẪN VÔ ĐỊCH"},
                                              {"line1": "HUẤN LUYỆN VIÊN BỊ CHÊ", "line2": "THÀNH HUYỀN THOẠI"}])
        self.assertEqual(YT.thumb_line("một hai ba bốn năm sáu bảy tám chín"), "MỘT HAI BA BỐN NĂM SÁU")   # cắt ở dấu cách


class ForeignWords(unittest.TestCase):
    def test_nhan_ra_tu_nuoc_ngoai(self):
        from app import languages as LG
        self.assertEqual(LG.foreign_words("Southampton thua Leicester, Ranieri cười. Em-báp-pê, Xao-thăm-tơn, nguyễn, khuya, giường."),
                         ["Southampton", "Leicester", "Ranieri"])

    def test_tu_them_cach_doc(self):
        from app import languages as LG
        C.save_settings({"vi_reading": {"Barca": "Bát xa"}})
        self.addCleanup(C.save_settings, {"vi_reading": None})
        self.assertTrue(LG.is_reading("Lét-xtơ") and LG.is_reading("Prê-mi-ơ Lích"))
        self.assertFalse(LG.is_reading("Southampton") or LG.is_reading("Ra-ni-e-ri Jones"))
        p = YT.create({"title": "Đọc tên"})
        P.update(p["id"], lambda pp: pp.update(scenes=[
            {"id": "s001", "text": "Southampton gặp Barca.", "tts": "Southampton gặp Barca.", "chunks": ["x"], "visual": {"type": "question", "line1": "a"}},
            {"id": "s002", "text": "Leicester và Ranieri.", "tts": "Leicester và Ranieri.", "chunks": ["x"], "visual": {"type": "question", "line1": "a"}}]))
        ans = {"items": {"Southampton": "Xao-thăm-tơn", "leicester": "Lét-xtơ", "Ranieri": "Ranieri"}}    # cách đọc còn chữ Tây → bỏ
        with mock.patch("app.claude_cli.ask_writer_json", return_value=ans) as m:
            added = YT.ensure_readings(p["id"], log)
        self.assertIn("- Southampton", m.call_args.args[1])
        self.assertNotIn("- Barca", m.call_args.args[1])                     # đã có trong bảng → không hỏi
        self.assertEqual(added, {"Southampton": "Xao-thăm-tơn", "Leicester": "Lét-xtơ"})
        self.assertEqual(LG.fix_reading("vi", "Southampton gặp Barca, tỉ số 2-1"), "Xao thăm tơn gặp Bát xa, tỉ số 2-1")   # đọc liền, tỉ số giữ
        with mock.patch("app.claude_cli.ask_writer_json", return_value=ans) as m:
            YT.ensure_readings(p["id"], log, ["s001"])
        m.assert_not_called()                                                # câu s001 đã đủ cách đọc
        with mock.patch("app.claude_cli.ask_writer_json", side_effect=RuntimeError("AI lỗi")):
            self.assertEqual(YT.ensure_readings(p["id"], log), {})           # AI lỗi → vẫn đọc tiếp
        C.save_settings({"vi_reading": None})


class OldVideoNames(unittest.TestCase):
    def test_sua_ten_doc_sai_video_cu(self):
        C.save_settings({"vi_reading": {"Barca": "Bát xa"}})
        self.addCleanup(C.save_settings, {"vi_reading": None})
        p = YT.create({"title": "Cũ"})
        q = {"type": "question", "line1": "a"}
        P.update(p["id"], lambda pp: pp.update(output="render/youtube.mp4", scenes=[
            {"id": "s001", "text": "Barca thắng.", "tts": "Barca thắng.", "chunks": ["x"], "audio": "a.wav", "visual": q},
            {"id": "s002", "text": "Trời mưa.", "tts": "Trời mưa.", "chunks": ["x"], "audio": "b.wav", "visual": q},
            {"id": "s003", "text": "Southampton thua.", "tts": "Southampton thua.", "chunks": ["x"], "audio": "c.wav", "visual": q}]))
        self.assertEqual(YT.names_todo(P.load(p["id"])), ["s001", "s003"])      # video cũ: câu có tên
        seen = {}
        with mock.patch("app.claude_cli.ask_writer_json", return_value={"items": {"Southampton": "Xao-thăm-tơn"}}), \
                mock.patch("app.tts.synth", side_effect=lambda pid, log, only=None: seen.setdefault("only", only)), \
                mock.patch("app.youtube.render") as r, mock.patch("app.youtube.description"):
            YT.fix_names(p["id"], log)
        self.assertEqual(seen["only"], ["s001", "s003"])                          # chỉ đọc lại câu có tên
        r.assert_called_once()                                                    # đã có video → dựng lại
        pp = P.load(p["id"])
        self.assertEqual(pp["scenes"][2]["read_as"], "Xao thăm tơn thua.")
        self.assertEqual(YT.names_todo(pp), [])
        C.save_settings({"vi_reading": {"Barca": "Bác-xa", "Southampton": "Xao-thăm-tơn"}})
        self.assertEqual(YT.names_todo(P.load(p["id"])), ["s001"])                # sửa bảng → đúng câu bị ảnh hưởng


if __name__ == "__main__":
    unittest.main()
