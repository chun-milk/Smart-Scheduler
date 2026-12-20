@echo off
cd /d D:\hw2
call .venv\Scripts\activate.bat
set PYTHONDONTWRITEBYTECODE=1
cls
echo ============================================
echo   Dev env ready - venv activated
echo.
echo   Commands:
echo     pytest -q          run tests
echo     python src\llm.py  test DeepSeek API
echo.
echo ============================================
cmd /k
