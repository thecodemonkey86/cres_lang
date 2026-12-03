@echo off
rem Baut crescc ohne Rust aus dem eingecheckten C-Startpunkt (Meilenstein M8), mit MSVC.
rem
rem   cres-compiler\bootstrap\bootstrap.cmd [--check-seed]
rem
rem 1. Stufe 0: bootstrap\crescc.c mit der C-Laufzeit uebersetzen.
rem 2. Stufe 0 uebersetzt den Compiler aus dem Quelltext (C-Code gen1, Stufe 1).
rem 3. Stufe 1 uebersetzt ihn noch einmal (gen2). Fixpunkt: gen1 und gen2 sind gleich.
rem Mit --check-seed muss ausserdem gen1 gleich dem Startpunkt sein (er ist aktuell).
rem Ergebnis: cres-compiler\build\crescc.exe. Ist cl nicht im Suchpfad, wird die
rem Umgebung von Visual Studio ueber vswhere geladen.
setlocal

set "here=%~dp0"
set "here=%here:~0,-1%"
for %%i in ("%here%\..") do set "compiler=%%~fi"
for %%i in ("%compiler%\..") do set "root=%%~fi"
set "runtime=%compiler%\runtime"
set "build=%compiler%\build"
set "flags=/nologo /std:c17 /utf-8 /O2"

set check_seed=0
if "%~1"=="--check-seed" set check_seed=1

where cl >nul 2>nul
if errorlevel 1 call :msvc
where cl >nul 2>nul
if errorlevel 1 (
    echo Cannot find cl.exe; run from a developer command prompt or install Visual Studio with the C++ tools. 1>&2
    exit /b 1
)

if not exist "%build%\stage0" mkdir "%build%\stage0"
if not exist "%build%\stage1" mkdir "%build%\stage1"

echo Stage 0: building the seed with cl
pushd "%build%\stage0"
cl %flags% /I "%runtime%" "%here%\crescc.c" "%runtime%\cres_rt.c" /Fe:crescc.exe /link /STACK:16777216 >build.log
if errorlevel 1 (type build.log & popd & exit /b 1)
popd

echo Stage 1: the seed compiles cres-compiler
"%build%\stage0\crescc.exe" c --release "%root%\cresc\std" "%compiler%" "%build%\gen1.c"
if errorlevel 1 exit /b 1
rem Gleicht gen1 dem Startpunkt, entstuende Stufe 1 aus demselben C-Code wie Stufe 0;
rem Stufe 0 dient dann als Stufe 1, Stufe 2 prueft weiterhin den Fixpunkt.
fc /b "%here%\crescc.c" "%build%\gen1.c" >nul
if errorlevel 1 goto stage1
echo gen1 equals the seed; stage 0 serves as stage 1
copy /y "%build%\stage0\crescc.exe" "%build%\stage1\crescc.exe" >nul
if errorlevel 1 exit /b 1
goto stage2
:stage1
pushd "%build%\stage1"
cl %flags% /I "%runtime%" "%build%\gen1.c" "%runtime%\cres_rt.c" /Fe:crescc.exe /link /STACK:16777216 >build.log
if errorlevel 1 (type build.log & popd & exit /b 1)
popd

:stage2
echo Stage 2: stage 1 compiles cres-compiler again
"%build%\stage1\crescc.exe" c --release "%root%\cresc\std" "%compiler%" "%build%\gen2.c"
if errorlevel 1 exit /b 1

fc /b "%build%\gen1.c" "%build%\gen2.c" >nul
if errorlevel 1 (
    echo No fixpoint: stage 1 and stage 2 generated different C code 1>&2
    exit /b 1
)
echo Fixpoint reached: stage 1 and stage 2 generate the same C code.

copy /y "%build%\stage1\crescc.exe" "%build%\crescc.exe" >nul
if errorlevel 1 (
    echo Cannot replace %build%\crescc.exe; is it still running ^(for example as a language server^)? 1>&2
    exit /b 1
)
fc /b "%here%\crescc.c" "%build%\gen1.c" >nul
if errorlevel 1 (
    if "%check_seed%"=="1" (
        echo The seed bootstrap\crescc.c is out of date; refresh it with 1>&2
        echo   cres-compiler\build\crescc.exe c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c 1>&2
        exit /b 1
    )
    echo Note: the seed differs from the current compiler ^(refresh bootstrap\crescc.c^).
) else (
    echo The seed is up to date.
)
echo Built %build%\crescc.exe
exit /b 0

:msvc
set "vswhere=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%vswhere%" exit /b 0
for /f "usebackq delims=" %%i in (`"%vswhere%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vsdir=%%i"
if not defined vsdir exit /b 0
call "%vsdir%\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
exit /b 0
