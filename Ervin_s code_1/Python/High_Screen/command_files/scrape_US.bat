@echo off
setlocal

:: Set your desired values for market
:: Markets=['australia', 'japan', 'hong-kong', 'usa'],
set "market1=usa"

:: Change the script name as necessary
set "script_filename=daily_scrape.py"

:: Get the batch file's drive and path
set "batch_path=%~dp0"

:: Build the full paths
set "venv_path=%batch_path%..\\.venv"
set "script_path=%batch_path%.."

:: Run the Python script in terminal
"%venv_path%\Scripts\python.exe" "%script_path%\%script_filename%" %market1%