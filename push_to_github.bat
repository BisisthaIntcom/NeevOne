@echo off
cd /d "%~dp0"
where git >nul 2>nul
if errorlevel 1 (
  echo Git is not installed. Get it from https://git-scm.com/download/win and run this file again.
  pause
  exit /b 1
)
if not exist .git git init
git branch -M main
git remote remove origin >nul 2>nul
git remote add origin https://github.com/BisisthaIntcom/NeevOne.git
git add .
git commit -m "NeevOne app"
git push -u origin main
if errorlevel 1 (
  echo.
  echo The upload did not finish. Take a screenshot of this window and send it to Claude.
) else (
  echo.
  echo Done. Your code is at https://github.com/BisisthaIntcom/NeevOne
)
pause
