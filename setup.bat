@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 (echo. & echo Setup failed. See README.md. & pause & exit /b 1)
echo.
echo Setup complete. Start the app with:  python main.py
pause
