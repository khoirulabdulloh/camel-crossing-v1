@echo off
cd /d "%~dp0"
python tools\usb_bridge.py %*
pause
