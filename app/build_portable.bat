@echo off
rem Builds the portable MPRobotics GameField app: dist\MPRobotics GameField\MPRobotics GameField.exe
rem Copy that whole "MPRobotics GameField" folder to any Windows laptop; no Python needed there.
rem Needs (on THIS laptop only): pip install PySide6 qasync bleak pyinstaller
rem Close MPRobotics GameField before building.
rem It builds in a temporary folder outside OneDrive (OneDrive locks files while syncing),
rem then copies the result into dist\MPRobotics GameField. Settings and saved layouts (*.json)
rem already in dist\MPRobotics GameField are kept.
cd /d "%~dp0"
set "BUILD=%TEMP%\gamefield_build"
python -m PyInstaller --noconfirm --clean --windowed --name "MPRobotics GameField" ^
  --collect-submodules bleak --collect-submodules winrt ^
  --distpath "%BUILD%\dist" --workpath "%BUILD%\work" --specpath "%BUILD%" ^
  field_app.py
if errorlevel 1 (
  echo BUILD FAILED
  exit /b 1
)
copy /y "%~dp0README_app.txt" "%BUILD%\dist\MPRobotics GameField\README.txt" >nul
copy /y "%~dp0MPRobotics GameField (demo).bat" "%BUILD%\dist\MPRobotics GameField\MPRobotics GameField (demo).bat" >nul
rem Replace the program files; /XF keeps the json settings and layouts that are there.
robocopy "%BUILD%\dist\MPRobotics GameField" "%~dp0dist\MPRobotics GameField" /MIR /XF *.json /R:5 /W:2 /NFL /NDL /NJH /NJS /NP
if %errorlevel% geq 8 (
  echo COPY FAILED - is MPRobotics GameField still open, or is OneDrive busy? Close it and run this again.
  exit /b 1
)
echo.
echo Built: %~dp0dist\MPRobotics GameField
