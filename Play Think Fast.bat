@echo off
cd /d "%~dp0"
py -3.9 thinkfast.py
if errorlevel 1 pause
