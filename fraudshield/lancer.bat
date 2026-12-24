@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Premiere installation, quelques minutes...
  py -3 -m venv .venv || python -m venv .venv
)
if not exist .venv\Scripts\python.exe (
  echo Python est introuvable. Installez Python 3.13 depuis python.org, puis relancez.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo Installation impossible. Verifiez la connexion Internet.
  pause
  exit /b 1
)
.venv\Scripts\python.exe lancer.py
pause
