@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
echo ==== SETUP SAU KHI COPY TOOL SANG FOLDER MOI ====
echo Nho dong cua so run.bat truoc khi chay file nay.
echo.
set "VPY=%~dp0.venv\Scripts\python.exe"
if not exist "%VPY%" goto install
"%VPY%" -c "import sys" >nul 2>nul
if errorlevel 1 goto broken
"%VPY%" -m app.relocate
if errorlevel 1 goto install
goto ok

:broken
echo Thu vien cu khong dung duoc o day (may khac hoac da go Python). Cai lai tu dau...
if exist .venv_cu goto stuck
ren .venv .venv_cu
if errorlevel 1 goto stuck
echo Thu vien cu da doi ten thanh .venv_cu, cai xong ban xoa di cho nhe may.

:install
echo.
echo Can cai thu vien, tai khoang 3GB, mat vai phut den vai chuc phut...
call "%~dp0install.bat"
if not exist "%VPY%" goto fail
"%VPY%" -m app.relocate
if errorlevel 1 goto fail

:ok
echo.
echo ==== XONG! Bam run.bat de mo tool ====
pause
exit /b 0

:stuck
echo Khong doi ten duoc thu muc .venv. Hay dong run.bat, tu xoa thu muc .venv va .venv_cu roi chay lai setup.bat.
pause
exit /b 1

:fail
echo.
echo CO LOI: chup man hinh nay gui cho Claude.
pause
exit /b 1
