@echo off
setlocal

:: Set your desired values for market/ column setup/ intraday screen/scrape interval
:: Markets={'USA': 'america', 'Australia': 'australia', 'Hong Kong': 'hongkong', 'Singapore': 'singapore', 'Thailand': 'thailand' , 'Japan': 'japan', 'South Korea': 'korea'}
set "market=Japan"
set "column_setup=Intraday Screen"
set "intraday_screen=Intraday - AVAT"
set "scrape_interval=60"

:: Convert scrape_interval to integer
set /a "scrape_interval=%scrape_interval%"

:: Change the script name as necessary
set "script_filename=extract_TV_screen.py"

:: Get the batch file's drive and path
set "batch_path=%~dp0"

:: Build the full paths
set "venv_path=%batch_path%..\\.venv"
set "script_path=%batch_path%.."

:: Run the Python script in terminal
"%venv_path%\Scripts\python.exe" "%script_path%\%script_filename%" "%market%" --column_setup "%column_setup%" --screen "%intraday_screen%" --scrape_interval %scrape_interval%




:: Set output path
:: set "output_path=%batch_path%..\\script_output"

:: Navigate to output path
:: cd "%output_path%"

:: Code to save to output, but does not show in terminal
:: "%venv_path%\Scripts\python.exe" "%script_path%\%script_filename%" > output_log.txt 2>&1

pause
