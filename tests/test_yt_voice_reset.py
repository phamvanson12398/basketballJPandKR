"""↺ Trả cài đặt giọng YouTube về mặc định."""
from app import config as C, languages as LG, youtube as YT

from .helpers import Case


class VoiceReset(Case):
    def test_tra_ve_mac_dinh(self):
        from app.main import yt_voice_reset
        C.save_settings({"yt_voice": {"mode": "design", "instruct": "female, elderly, very high pitch", "speed": 1.3},
                         "vi_reading": {"Southampton": "Xao-thăm-tơn", "Barca": "Bác-ca"}})
        r = yt_voice_reset()
        self.assertEqual(YT.settings()["voice"], {})                              # video mới dùng giọng mặc định
        self.assertEqual(LG.vi_reading(), LG.DEFAULT_VI_READING)                  # bảng cách đọc về bảng có sẵn
        self.assertEqual(r["reading"]["Barca"], LG.DEFAULT_VI_READING["Barca"])
        p = YT.create({"title": "Sau khi đặt lại"})
        self.assertEqual((p["voice"]["mode"], p["voice"]["instruct"], p["voice"]["speed"]), ("design", "male, young adult, moderate pitch", 1.0))   # chưa có giọng mẫu → mô tả giọng nam trẻ
        from app import project as P
        from app.main import yt_save
        P.update(p["id"], lambda pp: pp.update(voice={"mode": "design", "instruct": "female, elderly", "speed": 1.2},
                                               scenes=[{"id": "s001", "text": "a", "tts": "a", "audio": "x.wav", "chunks": ["a"]}]))
        q = yt_save(p["id"], {"voice": {}})                                      # ↺ ở 1 video: về giọng mặc định, câu đã đọc cần đọc lại
        self.assertEqual((q["voice"]["instruct"], q["voice"]["speed"]), ("male, young adult, moderate pitch", 1.0))
        self.assertTrue(q["scenes"][0]["audio_stale"])
