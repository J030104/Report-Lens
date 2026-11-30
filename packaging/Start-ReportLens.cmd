@echo off
setlocal
if not "%~1"=="" (
  "%~dp0reportlens.exe" gui "%~1" --output "%LOCALAPPDATA%\ReportLens\viewer"
) else (
  "%~dp0reportlens.exe"
)
if errorlevel 1 pause
