@echo off
py -3 "%~dp0nuz.py" %*
exit /b %errorlevel%
