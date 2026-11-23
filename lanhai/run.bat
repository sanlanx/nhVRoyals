@echo off
setlocal
cd /d "%~dp0.."
if not "%LANHAI_PYTHON%"=="" (
  "%LANHAI_PYTHON%" -m lanhai.server --port 8776
) else (
  python -m lanhai.server --port 8776
)
endlocal
