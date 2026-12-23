@echo off
title Install OddLambda Studio 3.0
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Put these files inside your oddlambda-content-engine folder, the one with "Start Studio.bat", then run this again.
  pause
  exit /b 1
)
echo Close the Studio window first if it is open.
pause
echo 1/4 Checking the new version...
".venv\Scripts\python.exe" -c "import engine.pack, engine.results_pack, studio.server; print('OK')"
if errorlevel 1 goto failed
echo 2/4 Removing saved tokens from old error messages...
".venv\Scripts\python.exe" -m engine scrub
if errorlevel 1 goto failed
if not exist ".git" goto nogit
echo 3/4 Saving the update...
git rm -r -q --cached --ignore-unmatch .venv
git add .github cloud docs engine packages runtime skill studio tests .gitignore README.md CLOUD_TIMER.md "Install Update.bat"
git commit -q -m "OddLambda Studio 3.0: content packs"
echo 4/4 Sending it to GitHub...
".venv\Scripts\python.exe" -m engine sync --send
if errorlevel 1 goto failed
echo.
echo Done. Now open Start Studio.bat and choose Content packs.
pause
exit /b 0
:nogit
echo This folder is not linked to GitHub, so posts go out only while the Studio is open.
pause
exit /b 0
:failed
echo.
echo Something went wrong. Take a screenshot of this window and send it to Claude. Your posts and settings are not changed.
pause
exit /b 1
