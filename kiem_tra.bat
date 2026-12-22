@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv (
  echo Chua cai dat. Hay chay install.bat truoc.
  pause & exit /b 1
)
call .venv\Scripts\activate.bat
echo Dang kiem tra tool, mat khoang 1 phut. Khong dung toi video that cua ban.
python -m unittest discover -s tests -t .
if errorlevel 1 (
  echo.
  echo CO LOI: chup man hinh nay gui cho Claude.
) else (
  echo.
  echo TAT CA DEU ON.
)
pause
