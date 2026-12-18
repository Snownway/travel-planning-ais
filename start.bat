@echo off
cd /d "%~dp0"
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && (start "" pyw -3 app\main.py & exit /b 0)
start "" pythonw app\main.py
