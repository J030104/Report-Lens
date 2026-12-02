@echo off
setlocal
py -3 -c "import operator, sys; raise SystemExit(not operator.ge(sys.version_info, (3, 11)))" >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0packaging\source_bootstrap.py" %*
  goto finished
)
python -c "import operator, sys; raise SystemExit(not operator.ge(sys.version_info, (3, 11)))" >nul 2>nul
if not errorlevel 1 (
  python "%~dp0packaging\source_bootstrap.py" %*
  goto finished
)
echo ReportLens needs Python 3.11 or newer. Install it from https://www.python.org/downloads/ and launch again.
pause
exit /b 1
:finished
set "reportlens_status=%errorlevel%"
if not "%reportlens_status%"=="0" pause
exit /b %reportlens_status%
