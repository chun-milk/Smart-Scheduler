@echo off
chcp 65001 >nul
cd /d "D:\软工作业2-my-assistant"
echo ============================================
echo   软工作业2 开发环境已启动
echo   现在可以运行: pytest -q
echo   或者运行:    python src\llm.py
echo ============================================
call .venv\Scripts\activate.bat
cmd /k
