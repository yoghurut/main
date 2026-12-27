@echo off
cd /d "%~dp0"
python git_search.py
if %errorlevel% neq 0 pause
