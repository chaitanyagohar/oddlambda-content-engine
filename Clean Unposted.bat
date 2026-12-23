@echo off
title Clean unposted content
cd /d "%~dp0"
echo Close the Studio window first if it is open.
".venv\Scripts\python.exe" tools\clean_unposted.py
pause
