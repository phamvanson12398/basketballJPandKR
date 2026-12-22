"""📁 Copy tool sang folder khác."""
import json

from app import config as C
from app import relocate as R

from . import REAL_ROOT
from .helpers import Case, make

OLD = "/o_c/tool cũ"


class Relocate(Case):
    def setUp(self):
        super().setUp()
        self.cfg = C.ROOT / ".venv" / "pyvenv.cfg"
        self.cfg.parent.mkdir(exist_ok=True)
        self.addCleanup(self.cfg.unlink, True)
        self.addCleanup(R.MARK.unlink, True)
        self.settings(OLD)

    def settings(self, root):
        C.SETTINGS_FILE.write_text(json.dumps({"ready_dir": root + "/library/ready", "youtube_cookies_file": OLD + " 2/c.txt", "x": 1}), encoding="utf-8")

    def ready(self):
        return json.loads(C.SETTINGS_FILE.read_text(encoding="utf-8"))["ready_dir"]

    def test_lan_dau_doc_trong_venv(self):
        self.cfg.write_text(f"home = /usr\ncommand = /usr/bin/python3 -m venv {OLD}/.venv\n", encoding="utf-8")
        p = make(exported=OLD + "/library/ready/動画.mp4")
        self.assertEqual(R.fix(), 2)
        self.assertEqual(self.ready(), str(C.ROOT) + "/library/ready")
        self.assertEqual(json.loads((C.PROJECTS / p["id"] / "project.json").read_text(encoding="utf-8"))["exported"],
                         str(C.ROOT) + "/library/ready/動画.mp4")
        s = json.loads(C.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertEqual((s["youtube_cookies_file"], s["x"]), (OLD + " 2/c.txt", 1))      # folder tên gần giống → không đụng
        self.assertEqual(R.fix(), 0)

    def test_chuyen_nhieu_lan(self):
        """C → D → E: .venv vẫn ghi C, tool_path.txt ghi D."""
        self.cfg.write_text(f"command = python -m venv {OLD}/.venv\n", encoding="utf-8")
        R.MARK.write_text("/o_d/tool", encoding="utf-8")
        self.settings("/o_d/tool")
        self.assertEqual(R.fix(), 1)
        self.assertEqual(self.ready(), str(C.ROOT) + "/library/ready")
        self.assertEqual(R.MARK.read_text(encoding="utf-8"), str(C.ROOT))

    def test_khong_chuyen_thi_khong_sua(self):
        R.MARK.write_text(str(C.ROOT), encoding="utf-8")
        self.assertEqual((R.fix(), self.ready()), (0, OLD + "/library/ready"))
        R.MARK.write_text("/", encoding="utf-8")
        self.assertEqual(R.old_roots(), [])

    def test_bat_khong_ghi_cung_duong_dan(self):
        for n in ("run.bat", "kiem_tra.bat", "install.bat", "setup.bat"):
            with self.subTest(n):
                s = (REAL_ROOT / n).read_text(encoding="utf-8")
                self.assertNotIn("Scripts\\activate", s)       # activate.bat ghi cứng folder cũ → chuyển chỗ là hỏng
                self.assertIn("%~dp0", s)
