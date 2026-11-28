@echo off
title Schichtplaner Gelb
cd /d "%~dp0"
set PYTHONUTF8=1

rem Python suchen: zuerst der Windows-Starter "py", sonst "python"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo Python wurde nicht gefunden. Bitte melden.
  echo.
  pause
  exit /b 1
)

%PY% app.py %*
if errorlevel 1 (
  echo.
  echo Es ist ein Fehler aufgetreten. Bitte die Meldung oben abfotografieren und schicken.
  pause
)
