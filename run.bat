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
rem yt-dlp ban NIGHTLY (sua loi YouTube / Naver som nhat) + Deno + pytubefix (thu vien rieng cho YouTube)
rem (nightly chi cai rieng yt-dlp, khong keo ban thu nghiem cua thu vien khac); loi mang thi bo qua
python -m pip install -q -U "yt-dlp[default]" deno pytubefix >nul 2>&1
python -m pip install -q -U --pre --no-deps yt-dlp >nul 2>&1
rem psutil: nut Tam dung khan cap dong bang duoc ffmpeg / Claude dang chay
python -c "import psutil" >nul 2>&1 || python -m pip install -q psutil >nul 2>&1
python -m app.main %*
pause
