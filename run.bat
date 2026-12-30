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
rem Tool bi sap (Python tat dot ngot, ma loi khac 0) -> tu mo lai sau 5 giay, video dang lam tu chay tiep.
rem Chi tiet lan sap: library\_crash\ . Sap 5 lan lien tiep thi dung lai de ban xem loi.
set "ARGS=%*"
set /a RESTARTS=0
:run
python -m app.main %ARGS%
set "CODE=%ERRORLEVEL%"
if "%CODE%"=="0" goto end
echo.
echo  ============================================================
echo   [!] Tool bi tat dot ngot (ma loi %CODE%).
echo   Chi tiet luu o thu muc: library\_crash\
echo  ============================================================
set /a RESTARTS+=1
if %RESTARTS% GEQ 5 (
  echo   Da tu mo lai 5 lan van bi tat - dung lai. Gui file moi nhat trong library\_crash\ cho nguoi sua tool.
  goto end
)
echo   Tu mo lai sau 5 giay... ^(lan %RESTARTS%/5 - cac video dang lam se tu chay tiep, tab cu tu ket noi lai^)
timeout /t 5 /nobreak >nul
set "ARGS=%* --no-browser"
goto run
:end
pause
