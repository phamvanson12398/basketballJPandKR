@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv (
  echo Chua cai dat. Hay chay install.bat truoc.
  pause & exit /b 1
)
rem Khong dung activate.bat: file do ghi cung folder cu, chuyen tool sang cho khac la hong
set "VIRTUAL_ENV=%~dp0.venv"
set "PYTHONHOME="
set "PATH=%~dp0.venv\Scripts;%PATH%"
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
