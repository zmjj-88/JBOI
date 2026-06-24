@echo off
setlocal

set "NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
set "APP=%USERPROFILE%\Desktop\git\codex-content-app\server.js"

if not exist "%NODE%" (
  echo Node.js not found:
  echo %NODE%
  pause
  exit /b 1
)

if not exist "%APP%" (
  echo App not found:
  echo %APP%
  pause
  exit /b 1
)

"%NODE%" "%APP%"

if errorlevel 1 (
  echo.
  echo App exited with an error.
  pause
)
