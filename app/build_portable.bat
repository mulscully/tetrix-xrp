@echo off
rem Builds the portable TETRIX Field app: dist\TETRIX Field\TETRIX Field.exe
rem Copy that whole "TETRIX Field" folder to any Windows laptop; no Python needed there.
rem Needs (on THIS laptop only): pip install PySide6 qasync bleak pyinstaller
rem Close TETRIX Field before building.
rem It builds in a temporary folder outside OneDrive (OneDrive locks files while syncing),
rem then copies the result into dist\TETRIX Field. Settings and saved layouts (*.json)
rem already in dist\TETRIX Field are kept.
cd /d "%~dp0"
set "BUILD=%TEMP%\tetrix_field_build"
python -m PyInstaller --noconfirm --clean --windowed --name "TETRIX Field" ^
  --collect-submodules bleak --collect-submodules winrt ^
  --distpath "%BUILD%\dist" --workpath "%BUILD%\work" --specpath "%BUILD%" ^
  field_app.py
if errorlevel 1 (
  echo BUILD FAILED
  exit /b 1
)
copy /y "%~dp0README_app.txt" "%BUILD%\dist\TETRIX Field\README.txt" >nul
copy /y "%~dp0TETRIX Field (demo).bat" "%BUILD%\dist\TETRIX Field\TETRIX Field (demo).bat" >nul
rem Replace the program files; /XF keeps the json settings and layouts that are there.
robocopy "%BUILD%\dist\TETRIX Field" "%~dp0dist\TETRIX Field" /MIR /XF *.json /R:5 /W:2 /NFL /NDL /NJH /NJS /NP
if %errorlevel% geq 8 (
  echo COPY FAILED - is TETRIX Field still open, or is OneDrive busy? Close it and run this again.
  exit /b 1
)
echo.
echo Built: %~dp0dist\TETRIX Field
