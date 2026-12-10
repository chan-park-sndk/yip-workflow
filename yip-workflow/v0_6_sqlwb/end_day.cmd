@echo off
cd /d "%~dp0"
set /p NOTE=Today summary / next step: 
python yip.py log "END: %NOTE%"
python yip.py check
python yip.py dash --no-open
pause
