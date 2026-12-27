@echo off
rem Resolve the project environment without changing the current Conda session.
set "TASK_AGENT_PY="
if defined INVESTMENT_AGENT_PYTHON (
  set "TASK_AGENT_PY=%INVESTMENT_AGENT_PYTHON%"
  goto verify
)
if exist ".venv\Scripts\python.exe" set "TASK_AGENT_PY=%CD%\.venv\Scripts\python.exe"
if defined TASK_AGENT_PY goto verify
if /I "%CONDA_DEFAULT_ENV%"=="investment-agent" if exist "%CONDA_PREFIX%\python.exe" set "TASK_AGENT_PY=%CONDA_PREFIX%\python.exe"
if defined TASK_AGENT_PY goto verify
if exist "%USERPROFILE%\.conda\environments.txt" (
  for /f "usebackq delims=" %%E in ("%USERPROFILE%\.conda\environments.txt") do (
    if /I "%%~nxE"=="investment-agent" if exist "%%E\python.exe" set "TASK_AGENT_PY=%%E\python.exe"
  )
)
if defined TASK_AGENT_PY goto verify
for /f "delims=" %%P in ('where python.exe 2^>nul') do (
  if exist "%%~dpPenvs\investment-agent\python.exe" set "TASK_AGENT_PY=%%~dpPenvs\investment-agent\python.exe"
)
if defined TASK_AGENT_PY goto verify
for /f "delims=" %%P in ('python -c "import sys,fastapi,langgraph,streamlit;print(sys.executable)" 2^>nul') do set "TASK_AGENT_PY=%%P"
:verify
if defined TASK_AGENT_PY if exist "%TASK_AGENT_PY%" exit /b 0
echo Could not locate investment-agent. Set INVESTMENT_AGENT_PYTHON to its python.exe.
exit /b 1
