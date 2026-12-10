MPRobotics GameField - runs a match for up to 3 robots from one laptop
MPRobotics 1168 - Malvern Preparatory School

INSTALL: copy this whole folder anywhere (Desktop, USB stick, C:\Robotics). Double-click "MPRobotics GameField.exe".
The first time, Windows may say "Windows protected your PC": click More info -> Run anyway.
Turn Bluetooth on. Plug Xbox controllers in by USB (or an Xbox Wireless Adapter).

TRY IT WITHOUT ROBOTS: double-click "MPRobotics GameField (demo).bat" (pretend robots and controllers).

SET UP A MATCH
 1. Switch the robots on. They appear in the Robots list.
 2. Drag each robot onto Red, Blue or Green. Its status light turns that color.
 3. Drag a controller (or the Keyboard) onto the Controller slot of each spot.
    Double-click a controller to make it rumble; double-click a robot to make it blink.
 4. Pick each spot's drive style in its Drive box (1 one stick, 2 two-stick arcade, 3 tank).
 5. Match > Autonomous settings: length of autonomous, or off.
 6. Start match (F5) starts every robot at once. Stop match (F6) stops them all.
 Drop onto a taken slot to swap the two. Drag back to its list to take it off the field.
 Nothing can be moved during a match. The Keyboard drives with the arrow keys, only while
 this window is selected.

FILES SAVED IN THIS FOLDER
 field_app_settings.json   autonomous settings and robot nicknames
 last_field_layout.json    the field as you left it (comes back next time)
 *.json from File > Save field layout as...   your saved layouts

The older Python programs (pc_controller.py, field_controller.py) are kept on the teacher laptop as a backup.
