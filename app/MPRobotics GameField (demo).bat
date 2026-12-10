@echo off
rem Opens MPRobotics GameField with pretend robots and controllers, to try it without hardware.
rem Works from the portable folder (next to MPRobotics GameField.exe) and from the app\ source folder.
if exist "%~dp0MPRobotics GameField.exe" (
  start "" "%~dp0MPRobotics GameField.exe" --demo
  exit /b
)
if exist "%~dp0dist\MPRobotics GameField\MPRobotics GameField.exe" (
  start "" "%~dp0dist\MPRobotics GameField\MPRobotics GameField.exe" --demo
  exit /b
)
echo MPRobotics GameField.exe not found. Build it first with build_portable.bat,
echo or open the folder dist\MPRobotics GameField and run it from there.
pause
