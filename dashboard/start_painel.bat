@echo off
title Painel Central - Server
cd /d "%~dp0.."
".venv\Scripts\python.exe" dashboard\server.py
pause
