@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title PSIP - Interaktywna mapa H3 / BDOT10K

where py >nul 2>nul
if %errorlevel%==0 (
    set "PYCMD=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo BRAK PYTHONA. Zainstaluj Python 3 z python.org i wlacz Add to PATH.
        pause
        exit /b 1
    )
    set "PYCMD=python"
)

%PYCMD% -c "import PIL, psycopg2, reportlab, shapefile, pyproj" >nul 2>nul
if errorlevel 1 (
    echo Instalowanie bibliotek Pillow, psycopg2-binary i reportlab...
    %PYCMD% -m pip install -r "%~dp0requirements_tkinter.txt"
    if errorlevel 1 (
        echo BLAD INSTALACJI. Sprobuj uruchomic jako zwykly uzytkownik z internetem.
        pause
        exit /b 1
    )
)
%PYCMD% "%~dp0app\tkinter\mapa_h3_tk.py"
if errorlevel 1 (
    echo Nie udalo sie uruchomic programu.
    pause
)
