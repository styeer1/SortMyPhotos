@echo off
cd /d D:\SortMyPhotos

echo Mazu stary build...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "SortMyPhotos.spec" del /q "SortMyPhotos.spec"

echo Vytvarim novou verzi EXE...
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

echo.
echo Hotovo.
echo Nova verze je zde:
echo D:\SortMyPhotos\dist\SortMyPhotos.exe
pause