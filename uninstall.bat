@echo off
cd /d "%~dp0"
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v VerifyPop /f >nul 2>nul
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\VerifyPop.bat" 2>nul
python -m verifypop.shortcuts --remove 2>nul
echo VerifyPop will no longer start with Windows, and its shortcuts were removed.
echo Quit it from the tray icon if it is still running.
echo Settings are in %APPDATA%\VerifyPop ^(delete that folder to remove them^).
echo Saved app passwords are in Windows Credential Manager under "VerifyPop".
pause
