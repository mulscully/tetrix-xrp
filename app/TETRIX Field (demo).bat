@echo off
rem Opens TETRIX Field with pretend robots and controllers, to try it without hardware.
rem Works from the portable folder (next to TETRIX Field.exe) and from the app\ source folder.
if exist "%~dp0TETRIX Field.exe" (
  start "" "%~dp0TETRIX Field.exe" --demo
  exit /b
)
if exist "%~dp0dist\TETRIX Field\TETRIX Field.exe" (
  start "" "%~dp0dist\TETRIX Field\TETRIX Field.exe" --demo
  exit /b
)
echo TETRIX Field.exe not found. Build it first with build_portable.bat,
echo or open the folder dist\TETRIX Field and run it from there.
pause
