@echo off
:again
if exist "%~dp0go.txt" goto end
set /a n+=1
if %n%==20 goto end
ping -n 2 127.0.0.1 >nul
goto again
:end
echo late
echo x>"%~dp0done.txt" & exit
