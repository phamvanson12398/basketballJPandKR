@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv (
  echo Chua cai dat. Hay chay install.bat truoc.
  pause & exit /b 1
)
call .venv\Scripts\activate.bat
rem yt-dlp cu hay bi YouTube chan -> cap nhat nhanh moi lan mo tool (loi mang thi bo qua)
python -m pip install -q -U "yt-dlp[default]" deno >nul 2>&1
python -m app.main %*
pause
