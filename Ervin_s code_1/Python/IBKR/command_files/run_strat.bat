@echo off
setlocal

rem Get the batch file's drive and path
set "batch_path=%~dp0"

rem Build the full paths
set "venv_path=%batch_path%..\\.venv"
set "script_path=%batch_path%.."

rem Change the script name as necessary
set "script_filename=strategy_gappers_working.py"

rem Set output path
set "output_path=%batch_path%..\\script_output"

rem Navigate to output path
cd "%output_path%"

rem Run the Python script in terminal
"%venv_path%\Scripts\python.exe" "%script_path%\%script_filename%"

rem Code to save to output, but does not show in terminal
rem "%venv_path%\Scripts\python.exe" "%script_path%\%script_filename%" > output_log.txt 2>&1

pause
