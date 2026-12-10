@echo off
cd /d "%~dp0"
title YIP Control App - keep open, Ctrl+C to stop
python yip_app.py
if errorlevel 1 py yip_app.py
pause
