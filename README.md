# RadioMaster T8L UFDS Bridge

Python bridge that allows the RadioMaster T8L controller to work
with Ukrainian Fight Drone Simulator (UFDS) through vJoy.

## Why is this needed?

RadioMaster T8L exposes its switches as joystick axes rather than
standard HID buttons.

UFDS expects button inputs for several drone functions.

This bridge converts T8L switch positions into virtual vJoy buttons.

## Current mapping

| T8L control | Windows input | vJoy output |
|---|---|---|
| SA | Rotation Z | Button 1 |
| SE | Rotation Y | Button 2 |
| SB Up | Slider | Button 3 |
| SB Down | Slider | Button 4 |
| SC Up | Dial | Button 5 |
| SC Down | Dial | Button 6 |

The four stick axes are forwarded directly to vJoy.

## Requirements

- Windows 10/11
- Python 3.12+
- RadioMaster T8L
- vJoy
- UFDS

## Installation
```powershell
python -m pip install -r requirements.txt
## Diagnose T8L

python t8l_ufds_bridge.py --diagnose
## Run

python t8l_ufds_bridge.py --debug
