@echo off
rem Starts H1 Explorer from the environment made in docs/install_windows.md.
set "APP=%USERPROFILE%\h1explorer-env\Scripts\h1explorer.exe"
if not exist "%APP%" (
  echo H1 Explorer is not installed in %USERPROFILE%\h1explorer-env
  echo Follow docs/install_windows.md first.
  pause
  exit /b 1
)
"%APP%" %*
if errorlevel 1 pause
