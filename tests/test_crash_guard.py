"""💥 Tool sập ở tầng thư viện: ghi lại luồng nào đang chạy dòng nào (library/_crash); run.bat tự mở lại."""
import faulthandler
import time
from pathlib import Path

from app import main

from .helpers import Case

ROOT = Path(main.__file__).parent.parent


class CrashGuard(Case):
    def tearDown(self):
        faulthandler.disable()
        if main._crash_file:
            main._crash_file.close()
        super().tearDown()

    def test_ghi_va_bao_lan_sap_truoc(self):
        d = main.CRASH_DIR
        d.mkdir(parents=True, exist_ok=True)
        (d / "20200101-000000.log").write_text("")                                  # lần trước tắt bình thường
        (d / "20200102-000000.log").write_text("Fatal Python error: Segmentation fault\nThread 0x1 ...")
        prev = main.crash_guard()
        self.assertTrue(prev.endswith("20200102-000000.log"))
        self.assertFalse((d / "20200101-000000.log").exists())                       # file trống → xóa
        self.assertTrue(faulthandler.is_enabled())
        faulthandler.dump_traceback(file=main._crash_file, all_threads=True)          # như lúc sập: ghi được vào file
        main._crash_file.flush()
        self.assertIn("test_crash_guard", Path(main._crash_file.name).read_text(encoding="utf-8"))
        for i in range(15):
            (d / f"2019010{i % 9 + 1}-00000{i % 10}.log").write_text("x")
        time.sleep(0.01)
        main.crash_guard()
        self.assertLessEqual(len(list(d.glob("*.log"))), 11)                         # giữ 10 lần gần nhất + lần đang chạy

    def test_run_bat_tu_mo_lai(self):
        bat = (ROOT / "run.bat").read_text(encoding="utf-8")
        self.assertIn('if "%CODE%"=="0" goto end', bat)
        self.assertIn("goto run", bat)
        self.assertIn("--no-browser", bat)
        self.assertIn("GEQ 5", bat)
        self.assertTrue(bat.isascii())
