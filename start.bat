@echo off
chcp 65001 >nul
title Schichtplaner Gelb
cd /d "%~dp0"

rem Node.js aus dem Unterordner "node" verwenden, falls vorhanden (ZIP-Version, ohne Installation)
if exist "%~dp0node\node.exe" set "PATH=%~dp0node;%PATH%"

where node >nul 2>nul
if errorlevel 1 (
  echo.
  echo Node.js wurde nicht gefunden.
  echo Bitte die ZIP-Version von https://nodejs.org herunterladen ^(Windows, x64, .zip^),
  echo entpacken und den Inhalt in den Ordner "node" neben dieser Datei legen.
  echo Siehe LOKAL-STARTEN.md
  echo.
  pause
  exit /b 1
)

if not exist node_modules (
  echo Erster Start: lade benoetigte Pakete, das dauert ein paar Minuten ...
  call npm install --no-audit --no-fund
  if errorlevel 1 goto fehler
)

call npx tsx scripts/lokal-vorbereiten.ts
if errorlevel 2 (
  start "" http://localhost:3000
  goto ende
)
if errorlevel 1 goto fehler

if not exist .next\BUILD_ID (
  echo Baue die App, das dauert etwa eine Minute ...
  call npm run build
  if errorlevel 1 goto fehler
  copy /y .quellstand .next\QUELLSTAND >nul
)

echo.
echo Schichtplaner laeuft. Im Browser oeffnen: http://localhost:3000
echo Zum Beenden dieses Fenster schliessen.
echo.
start "" cmd /c "timeout /t 4 >nul & start http://localhost:3000"
call npm start
goto ende

:fehler
echo.
echo Es ist ein Fehler aufgetreten. Bitte die Meldung oben abfotografieren und schicken.
pause
:ende
