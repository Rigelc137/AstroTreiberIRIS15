@echo off
rem Startet den Iris-15-Alpaca-Treiber per Doppelklick.
rem Beenden mit Strg+C (nicht mit dem X), damit Kamera und PVCAM sauber schliessen.
title Iris 15 Alpaca-Treiber
cd /d "%~dp0"
".venv\Scripts\python.exe" app.py
echo.
echo Treiber beendet.
pause
