@echo off
REM SPDX-License-Identifier: AGPL-3.0-or-later
REM Compila dist\OpenCareClient.exe (un solo file, senza console).
setlocal
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% --version >nul 2>nul || (
  echo Python non trovato: installa Python 3.12 da python.org e riprova.
  exit /b 1
)

if not exist ".venv-build\Scripts\python.exe" (
  echo Creo l'ambiente di compilazione...
  %PY% -m venv .venv-build || exit /b 1
)

echo Installo le dipendenze...
.venv-build\Scripts\python.exe -m pip install --upgrade pip || exit /b 1
.venv-build\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1

echo Compilo l'eseguibile...
.venv-build\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name OpenCareClient ^
  --collect-all webview ^
  --collect-all pythonnet ^
  --collect-all clr_loader ^
  client.py || exit /b 1

if not exist "dist\OpenCareClient.exe" (
  echo.
  echo ERRORE: PyInstaller non ha creato dist\OpenCareClient.exe.
  echo Il file build\OpenCareClient\OpenCareClient.pkg e solo un passaggio interno:
  echo leggi gli errori qui sopra e riprova.
  exit /b 1
)

echo.
echo Fatto: "%cd%\dist\OpenCareClient.exe"
echo (build\OpenCareClient\OpenCareClient.pkg e un file temporaneo: non serve)
echo Controllo rapido: "%cd%\dist\OpenCareClient.exe" --selftest
endlocal
