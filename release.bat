@echo off
cd /d D:\SortMyPhotos

echo =========================
echo RELEASE START
echo =========================

REM Nacteni verze
set /p VERSION=<version.txt
echo Verze: %VERSION%

echo.
echo --- Cisteni stareho buildu ---
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "SortMyPhotos.spec" del /q "SortMyPhotos.spec"

echo.
echo --- Build EXE ---
python -m PyInstaller ^
 --onefile ^
 --windowed ^
 --name "SortMyPhotos" ^
 --icon "assets\app_icon.ico" ^
 --add-data "assets\app_icon.ico;assets" ^
 --add-data "version.txt;." ^
 --add-data "assets\places.tsv.gz;assets" ^
 --add-data "assets\GEONAMES_LICENSE.txt;assets" ^
 app.py

if errorlevel 1 (
    echo CHYBA pri build EXE
    pause
    exit /b
)

echo.
echo --- Build SETUP ---
"d:\Programy\Inno Setup 6\ISCC.exe" installer.iss

if errorlevel 1 (
    echo CHYBA pri build SETUP
    pause
    exit /b
)

echo.
echo =========================
echo HOTOVO
echo =========================
echo Vysledek:
echo installer_output\SortMyPhotos_%VERSION%_Setup.exe

pause