T8L -> UFDS PYTHON BRIDGE
==========================

Purpose
-------
The RadioMaster T8L sends its switches to Windows as joystick AXES rather than
normal HID buttons. This bridge reads the physical RADIOMASTER SIM device and
creates a vJoy device that UFDS can bind as a normal joystick with six buttons.

Observed T8L mapping used by the script
---------------------------------------
SA -> Rotation Z
SE -> Rotation Y
SB -> Slider
SC -> Dial

Default virtual button mapping
------------------------------
SA high     -> vJoy Button 1
SE high     -> vJoy Button 2
SB low      -> vJoy Button 3
SB high     -> vJoy Button 4
SC low      -> vJoy Button 5
SC high     -> vJoy Button 6

The middle position of SB/SC presses no virtual button.

IMPORTANT: Pygame/SDL does not guarantee joystick axis order on every PC.
Run --diagnose before using the bridge.


1. Install and configure vJoy
-----------------------------
Install a current vJoy driver for Windows.

In "Configure vJoy", enable Device 1 with:
  - X axis
  - Y axis
  - Z axis
  - Rx axis
  - at least 6 buttons

Apply the vJoy configuration.


2. Install Python dependencies
------------------------------
Open Command Prompt/PowerShell in the folder with these files and run:

  python -m pip install -r requirements_t8l_ufds.txt

The dependency file uses:
  pygame
  pyvjoyffb

pyvjoyffb exposes the Python module as "pyvjoy" and supports the same standard
set_axis / set_button API used by this bridge.


3. Verify the physical T8L axes FIRST
-------------------------------------
Connect T8L in simulator/USB mode.

Run:

  python t8l_ufds_bridge.py --debug

You should see 8 values A0..A7.

Expected default mapping:
  A0..A3 = the four stick axes
  A4     = SE / Rotation Y
  A5     = SA / Rotation Z
  A6     = SC / Dial
  A7     = SB / Slider

Move one control at a time.

If your A6/A7 are swapped (or anything else differs), edit these constants at
the top of t8l_ufds_bridge.py:

  INPUT_SE
  INPUT_SA
  INPUT_SC_DIAL
  INPUT_SB_SLIDER


4. Test the bridge
------------------
Run:

  python t8l_ufds_bridge.py --debug

You should see something like:

  SA:-1.00 SE:+1.00 SB:0.00 SC:-1.00 | B1=0 B2=1 B3=0 B4=0 B5=1 B6=0

Move SA/SE/SB/SC and confirm B1..B6 change as expected.

Then open:

  Win + R -> joy.cpl

Select the vJoy device and verify:
  - the 4 virtual axes follow the T8L sticks
  - Buttons 1..6 react to the T8L switches


5. UFDS
-------
Keep this script running, then start UFDS.

Bind UFDS to the vJoy device, not directly to RADIOMASTER SIM.

If UFDS sees both the physical T8L and vJoy and chooses the wrong controller,
HidHide can be used later to hide RADIOMASTER SIM from UFDS while still
allowing python.exe to read it. Do NOT enable HidHide until the bridge itself
works correctly in joy.cpl.


If a switch is reversed
-----------------------
At the top of the script change, for example:

  INVERT_SA = True

Equivalent options exist for SE, SB and SC.


If stick directions are reversed
--------------------------------
Prefer normal UFDS calibration first.

If needed, change one of:

  INVERT_X = True
  INVERT_Y = True
  INVERT_Z = True
  INVERT_RX = True


Stop
----
Press Ctrl+C in the bridge window.

The script releases all virtual buttons and centers the vJoy axes on exit.
