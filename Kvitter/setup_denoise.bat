@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 goto no_python

if not exist ".venv-denoise\Scripts\python.exe" (
  py -3.10 -m venv ".venv-denoise"
  if errorlevel 1 goto failed
)

".venv-denoise\Scripts\python.exe" -m pip install -r requirements-denoise.txt
if errorlevel 1 goto failed

echo.
echo Biodenoising environment is ready. Return to the app and reload the page.
pause
goto end

:no_python
echo Python 3.10 and the Python Launcher (py) are required.
:failed
echo.
echo Biodenoising setup failed. Read the error above and check README.md.
pause
exit /b 1

:end
endlocal
