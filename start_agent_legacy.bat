@echo off
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
call scripts\resolve_agent_python.bat
if errorlevel 1 exit /b 1
"%TASK_AGENT_PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
if errorlevel 1 pause
endlocal
