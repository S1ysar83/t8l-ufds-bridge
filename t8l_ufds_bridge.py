#!/usr/bin/env python3
"""
RadioMaster T8L -> vJoy bridge for UFDS (Windows)

What it does:
  * Finds the physical "RADIOMASTER SIM" joystick.
  * Copies the four stick axes to vJoy.
  * Converts T8L switch axes into six vJoy buttons.

Default mapping based on the T8L layout observed in Windows:
  input axis 0 -> vJoy X
  input axis 1 -> vJoy Y
  input axis 2 -> vJoy Z
  input axis 3 -> vJoy Rx

  SE -> input axis 4 (Rotation Y) -> vJoy Button 2
  SA -> input axis 5 (Rotation Z) -> vJoy Button 1
  SC -> input axis 6 (Dial)       -> vJoy Button 5/6
  SB -> input axis 7 (Slider)     -> vJoy Button 3/4

IMPORTANT:
SDL/Pygame does not guarantee that every joystick exposes axes in the same
order. Run this first:

    py t8l_ufds_bridge.py --diagnose

If the indices differ on your PC, edit INPUT_* constants below.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass

try:
    import pygame
except ImportError:
    print(
        "ERROR: pygame is not installed.\n"
        "Install dependencies with:\n"
        "  py -m pip install -r requirements_t8l_ufds.txt",
        file=sys.stderr,
    )
    raise SystemExit(2)

try:
    import pyvjoy
except (ImportError, OSError) as exc:
    print(
        "ERROR: pyvjoy / vJoy interface could not be loaded.\n"
        "1) Install/configure vJoy first.\n"
        "2) Install Python dependencies:\n"
        "   py -m pip install -r requirements_t8l_ufds.txt\n"
        f"Details: {exc}",
        file=sys.stderr,
    )
    raise SystemExit(2)


# ---------------------------------------------------------------------------
# USER CONFIGURATION
# ---------------------------------------------------------------------------

DEVICE_NAME_SUBSTRING = "RADIOMASTER SIM"
VJOY_DEVICE_ID = 1

# Physical T8L axis indices as seen by Pygame/SDL.
# Run --diagnose before first real use and adjust these only if necessary.
INPUT_X = 0
INPUT_Y = 1
INPUT_Z = 2
INPUT_RX = 3

# Known switch mapping from your T8L:
INPUT_SE = 4       # Windows: Rotation Y
INPUT_SA = 5       # Windows: Rotation Z
INPUT_SC_DIAL = 6  # Windows: Dial
INPUT_SB_SLIDER = 7  # Windows: Slider

# Switch threshold. T8L endpoint values should be close to -1.0 / 0.0 / +1.0.
SWITCH_THRESHOLD = 0.55

# Poll frequency. 250 Hz ~= one update every 4 ms.
POLL_HZ = 250

# If a switch behaves backwards, change the corresponding value to True.
INVERT_SA = False
INVERT_SE = False
INVERT_SB = False
INVERT_SC = False

# Optional inversion for stick axes. Normally keep False and calibrate in UFDS.
INVERT_X = False
INVERT_Y = False
INVERT_Z = False
INVERT_RX = False

# ---------------------------------------------------------------------------
# BUTTON RULES
#
# Current layout gives six virtual buttons:
#
#   SA high       -> Button 1
#   SE high       -> Button 2
#   SB low        -> Button 3
#   SB high       -> Button 4
#   SC low        -> Button 5
#   SC high       -> Button 6
#
# For the 3-position switches, the middle position presses neither button.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ButtonRule:
    button: int
    source: str
    position: str  # "low" or "high"


BUTTON_RULES = (
    ButtonRule(1, "SA", "high"),
    ButtonRule(2, "SE", "high"),
    ButtonRule(3, "SB", "low"),
    ButtonRule(4, "SB", "high"),
    ButtonRule(5, "SC", "low"),
    ButtonRule(6, "SC", "high"),
)


# vJoy constants for the four output axes.
VJOY_AXIS_MAP = (
    (INPUT_X, pyvjoy.HID_USAGE_X, INVERT_X),
    (INPUT_Y, pyvjoy.HID_USAGE_Y, INVERT_Y),
    (INPUT_Z, pyvjoy.HID_USAGE_Z, INVERT_Z),
    (INPUT_RX, pyvjoy.HID_USAGE_RX, INVERT_RX),
)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def apply_invert(value: float, invert: bool) -> float:
    return -value if invert else value


def normalized_to_vjoy(value: float) -> int:
    """
    Convert Pygame's -1.0..+1.0 axis range to vJoy's 1..0x8000 range.
    """
    value = clamp(value, -1.0, 1.0)
    return int(round(((value + 1.0) / 2.0) * (0x8000 - 1))) + 1


def find_radiomaster(name_substring: str):
    pygame.init()
    pygame.joystick.init()

    count = pygame.joystick.get_count()
    if count == 0:
        raise RuntimeError("No joystick devices found by Pygame.")

    matches = []
    devices = []

    for index in range(count):
        js = pygame.joystick.Joystick(index)
        js.init()
        name = js.get_name()
        devices.append((index, name, js.get_numaxes(), js.get_numbuttons()))
        if name_substring.lower() in name.lower():
            matches.append(js)

    if not matches:
        lines = ["RADIOMASTER SIM was not found. Pygame sees:"]
        for index, name, axes, buttons in devices:
            lines.append(f"  [{index}] {name!r}  axes={axes} buttons={buttons}")
        raise RuntimeError("\n".join(lines))

    if len(matches) > 1:
        print(
            f"WARNING: found {len(matches)} devices matching {name_substring!r}; "
            f"using the first one: {matches[0].get_name()!r}"
        )

    return matches[0]


def print_device_info(js) -> None:
    print(f"Physical device : {js.get_name()}")
    print(f"Axes            : {js.get_numaxes()}")
    print(f"Buttons         : {js.get_numbuttons()}")
    print(f"Hats            : {js.get_numhats()}")


def diagnose(js) -> None:
    """
    Live axis monitor. Ctrl+C exits.

    Move one physical control at a time and watch which AXIS number changes.
    """
    print_device_info(js)
    print()
    print("DIAGNOSE MODE")
    print("Move one control at a time. Ctrl+C to stop.")
    print("Expected on this T8L:")
    print("  axis 4 = SE / Rotation Y")
    print("  axis 5 = SA / Rotation Z")
    print("  axis 6 = SC / Dial")
    print("  axis 7 = SB / Slider")
    print()

    num_axes = js.get_numaxes()
    if num_axes < 8:
        print(
            f"WARNING: only {num_axes} axes are visible. "
            "The default mapping expects 8."
        )

    try:
        while True:
            pygame.event.pump()
            values = [js.get_axis(i) for i in range(num_axes)]
            formatted = "  ".join(
                f"A{i}:{value:+.3f}" for i, value in enumerate(values)
            )
            print("\r" + formatted + " " * 10, end="", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nStopped.")


def read_switches(js) -> dict[str, float]:
    values = {
        "SA": js.get_axis(INPUT_SA),
        "SE": js.get_axis(INPUT_SE),
        "SB": js.get_axis(INPUT_SB_SLIDER),
        "SC": js.get_axis(INPUT_SC_DIAL),
    }

    if INVERT_SA:
        values["SA"] *= -1.0
    if INVERT_SE:
        values["SE"] *= -1.0
    if INVERT_SB:
        values["SB"] *= -1.0
    if INVERT_SC:
        values["SC"] *= -1.0

    return values


def position_active(value: float, position: str) -> bool:
    if position == "low":
        return value < -SWITCH_THRESHOLD
    if position == "high":
        return value > SWITCH_THRESHOLD
    raise ValueError(f"Unknown position: {position}")


def validate_axis_count(js) -> None:
    used_indices = [
        INPUT_X,
        INPUT_Y,
        INPUT_Z,
        INPUT_RX,
        INPUT_SA,
        INPUT_SE,
        INPUT_SB_SLIDER,
        INPUT_SC_DIAL,
    ]
    required = max(used_indices) + 1
    actual = js.get_numaxes()

    if actual < required:
        raise RuntimeError(
            f"The configured mapping uses axis index {required - 1}, "
            f"but this device exposes only {actual} axes.\n"
            "Run with --diagnose and update the INPUT_* constants."
        )


def reset_vjoy(vj) -> None:
    try:
        vj.reset_buttons()
    except Exception:
        # Some wrappers/drivers may not expose reset_buttons reliably.
        for button in range(1, 7):
            try:
                vj.set_button(button, 0)
            except Exception:
                pass

    center = normalized_to_vjoy(0.0)
    for _, usage, _ in VJOY_AXIS_MAP:
        try:
            vj.set_axis(usage, center)
        except Exception:
            pass


def run_bridge(js, debug: bool) -> None:
    validate_axis_count(js)

    try:
        vj = pyvjoy.VJoyDevice(VJOY_DEVICE_ID)
    except Exception as exc:
        raise RuntimeError(
            f"Could not acquire vJoy device {VJOY_DEVICE_ID}.\n"
            "Open Configure vJoy and make sure Device 1 is enabled with:\n"
            "  X, Y, Z, Rx axes and at least 6 buttons.\n"
            f"Details: {exc}"
        ) from exc

    print_device_info(js)
    print(f"vJoy device      : {VJOY_DEVICE_ID}")
    print(f"Polling          : {POLL_HZ} Hz")
    print()
    print("Virtual button map:")
    print("  SA high        -> Button 1")
    print("  SE high        -> Button 2")
    print("  SB low/high    -> Button 3 / Button 4")
    print("  SC low/high    -> Button 5 / Button 6")
    print()
    print("Bridge is RUNNING. Keep this window open while UFDS is running.")
    print("Press Ctrl+C to stop.")

    period = 1.0 / POLL_HZ
    last_buttons = {rule.button: None for rule in BUTTON_RULES}
    last_debug = 0.0

    try:
        while True:
            loop_start = time.perf_counter()
            pygame.event.pump()

            # 1) Copy the four stick axes to vJoy.
            for input_axis, vjoy_usage, invert in VJOY_AXIS_MAP:
                raw = js.get_axis(input_axis)
                raw = apply_invert(raw, invert)
                vj.set_axis(vjoy_usage, normalized_to_vjoy(raw))

            # 2) Convert switch-axis positions to vJoy buttons.
            switches = read_switches(js)
            button_states = {}

            for rule in BUTTON_RULES:
                pressed = position_active(switches[rule.source], rule.position)
                button_states[rule.button] = pressed

                # Send only when a virtual button changes.
                if last_buttons[rule.button] is None or last_buttons[rule.button] != pressed:
                    vj.set_button(rule.button, 1 if pressed else 0)
                    last_buttons[rule.button] = pressed

            # 3) Optional console debug output at ~10 Hz.
            now = time.perf_counter()
            if debug and now - last_debug >= 0.1:
                buttons_text = " ".join(
                    f"B{button}={'1' if state else '0'}"
                    for button, state in sorted(button_states.items())
                )
                print(
                    "\r"
                    f"SA:{switches['SA']:+.2f} "
                    f"SE:{switches['SE']:+.2f} "
                    f"SB:{switches['SB']:+.2f} "
                    f"SC:{switches['SC']:+.2f} | "
                    f"{buttons_text}   ",
                    end="",
                    flush=True,
                )
                last_debug = now

            # Fixed-rate polling with no busy spin.
            elapsed = time.perf_counter() - loop_start
            remaining = period - elapsed
            if remaining > 0:
                time.sleep(remaining)

    except KeyboardInterrupt:
        if debug:
            print()
        print("Stopping bridge...")
    finally:
        reset_vjoy(vj)
        pygame.joystick.quit()
        pygame.quit()
        print("vJoy reset. Done.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="RadioMaster T8L -> vJoy bridge for UFDS"
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="show all physical joystick axis values; does not use vJoy",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="while bridging, show switch values and virtual button states",
    )
    parser.add_argument(
        "--device-name",
        default=DEVICE_NAME_SUBSTRING,
        help=f"substring used to find the physical joystick "
             f"(default: {DEVICE_NAME_SUBSTRING!r})",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        js = find_radiomaster(args.device_name)

        if args.diagnose:
            diagnose(js)
            return 0

        run_bridge(js, debug=args.debug)
        return 0

    except RuntimeError as exc:
        print(f"\nERROR:\n{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

