@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Chua cai dat o folder nay. Hay copy ca folder sang cho moi roi chay install.bat o do.
  pause & exit /b 1
)
".venv\Scripts\python.exe" scripts\chuyen_folder.py %*
pause
