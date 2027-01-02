"""📤 YouTube: tải giọng đọc làm ở nơi khác cho từng câu."""
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf

from app import project as P, tts, youtube as YT
from app.config import ffmpeg_bin

from .helpers import Case


def mp3(sec=1.5, rate=44100, stereo=True) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "a.mp3"
        subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=%d:cl=stereo" % rate, "-f", "lavfi",
                        "-i", f"sine=frequency=220:duration={sec}:sample_rate={rate}", "-filter_complex",
                        "[0:a]atrim=0:0.5[s];[s][1:a]concat=n=2:v=0:a=1" + (",pan=stereo|c0=c0|c1=c0" if stereo else ""),
                        str(f)], check=True)
        return f.read_bytes()


class UploadAudio(Case):
    def proj(self):
        p = YT.create({"title": "Leicester 2016", "minutes": 4})
        return P.update(p["id"], lambda pp: pp.update(scenes=[
            {"id": "s001", "text": "Leicester vô địch.", "chunks": ["Leicester vô địch."]},
            {"id": "s002", "text": "Barca thua.", "chunks": ["Barca thua."], "audio": "audio/s002.wav", "duration": 1.0}]))

    def test_tai_len_va_giu_khi_doi_giong(self):
        p = self.proj()
        q = YT.upload_audio(p["id"], "s001", "ElevenLabs_cau1.mp3", mp3())
        s = q["scenes"][0]
        self.assertEqual((s["audio"], s["audio_src"], s["audio_file"]), ("audio/s001.wav", "upload", "ElevenLabs_cau1.mp3"))
        a, sr = sf.read(str(P.pdir(p["id"]) / s["audio"]))
        self.assertEqual((sr, a.ndim), (tts.SR, 1))                                    # wav mono 24 kHz như giọng tool
        self.assertAlmostEqual(s["duration"], 1.5 + tts.PAUSE_SEC, delta=0.15)       # đã cắt 0,5 s im lặng đầu
        self.assertNotIn("s001", YT.names_todo(q))                                    # không bị đọc đè vì bảng cách đọc
        from app.main import yt_save
        r = yt_save(p["id"], {"voice": {"mode": "design", "instruct": "female, elderly", "speed": 1.2}})
        by = {x["id"]: x for x in r["scenes"]}
        self.assertFalse(by["s001"].get("audio_stale"))                              # giọng tải lên giữ nguyên
        self.assertTrue(by["s002"].get("audio_stale"))
        d = YT.drop_upload(p["id"], "s001")                                           # ↩ bỏ → cần đọc lại bằng giọng tool
        self.assertTrue(d["scenes"][0]["audio_stale"])
        self.assertNotIn("audio_src", d["scenes"][0])

    def test_file_sai(self):
        p = self.proj()
        with self.assertRaises(RuntimeError):
            YT.upload_audio(p["id"], "s001", "a.txt", b"abc")
        with self.assertRaises(RuntimeError):
            YT.upload_audio(p["id"], "s001", "a.mp3", b"not audio")
        with self.assertRaises(RuntimeError):
            YT.upload_audio(p["id"], "s999", "a.mp3", mp3())
