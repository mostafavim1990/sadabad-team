@echo off
chcp 65001 >nul
cd /d "%~dp0"
python extract_data.py
if errorlevel 1 pause
pause
