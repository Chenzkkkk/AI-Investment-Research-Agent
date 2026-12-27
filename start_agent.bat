@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=0"
set "PYTHONIOENCODING=utf-8"
call scripts\resolve_agent_python.bat
if errorlevel 1 exit /b 1
if /I "%~1"=="--check" goto check
if /I "%~1"=="--check-choice" goto choice
if /I "%~1"=="--stop" goto stop
if /I "%~1"=="--status" goto status
if /I "%~1"=="--serve" goto serve
"%TASK_AGENT_PY%" -X utf8=0 -m web.launch --open
if errorlevel 1 goto error
exit /b 0
:serve
"%TASK_AGENT_PY%" -X utf8=0 -m web.launch
exit /b %errorlevel%
:status
"%TASK_AGENT_PY%" -X utf8=0 -m web.launch --status
exit /b %errorlevel%
:stop
"%TASK_AGENT_PY%" -X utf8=0 -m web.launch --stop
exit /b %errorlevel%
:choice
"%TASK_AGENT_PY%" -X utf8=0 -m investment_agent choice-check --data
set "result=%errorlevel%"
pause
exit /b %result%
:error
pause
exit /b 1
:check
"%TASK_AGENT_PY%" -X utf8=0 -m investment_agent doctor
exit /b %errorlevel%
