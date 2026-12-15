@echo off
setlocal
cd /d "%~dp0"
echo === VerifyPop setup (run this once) ===

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found on PATH.
  echo Install Python 3.10+ from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^)
  echo or open this file from an "Anaconda Prompt".
  pause
  exit /b 1
)

python -c "import tkinter" 2>nul
if errorlevel 1 (
  echo Your Python has no tkinter. Reinstall Python from python.org with the "tcl/tk" option ticked.
  pause
  exit /b 1
)

echo Installing packages...
python -m pip install --user -q -r requirements.txt
if errorlevel 1 (
  echo Package install failed. See the messages above.
  pause
  exit /b 1
)

echo Creating Desktop and Start Menu shortcuts...
python -m verifypop.shortcuts
if errorlevel 1 (
  echo Could not create the shortcuts. See the messages above.
  pause
  exit /b 1
)

for /f "delims=" %%P in ('python -c "import sys,os;print(os.path.join(sys.exec_prefix,'pythonw.exe'))"') do set PYW=%%P
if not exist "%PYW%" set PYW=pythonw

echo.
echo Done. From now on, open VerifyPop from the "VerifyPop" icon on your Desktop or in the Start Menu.
echo To have it start by itself after every reboot, turn on Settings ^> General ^> Start with Windows.
start "" "%PYW%" "%~dp0run.pyw"
timeout /t 8 >nul
