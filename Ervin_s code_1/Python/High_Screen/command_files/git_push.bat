@echo off
cd /d "%~dp0"

:: Get the device name
for /f "delims=" %%a in ('hostname') do set "device_name=%%a"

:: Get the current user's name
set "current_user=%USERNAME%"

:: Create the commit message
set "commit_message=Made changes from %current_user% on %device_name%"

:: Perform Git operations
git add .
git status
git commit -am "%commit_message%"
git push origin main
pause