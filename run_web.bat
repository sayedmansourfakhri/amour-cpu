@echo off
title AMOUR web app - keep this window open
cd /d "%~dp0"
python web.py
if errorlevel 1 pause
