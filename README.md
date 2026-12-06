# HaloCode Air Mouse & controller

Turn a **Makeblock HaloCode** into a PC **Air Mouse Pointer** and **Xbox 360 Steering Wheel / Gamepad** over USB—while keeping Makeblock's original factory firmware 100% intact.

## Features
* **Stock Firmware Safe:** Runs as a standard MicroPython script in mBlock 5—no custom ROM flashing required.
* **Dual Modes:**
  * **Air Mouse Mode:** Point directly at your screen using Yaw + Pitch with a One-Euro adaptive filter and Anti-Slip Click Lock.
  * **Gamepad / Wheel Mode:** Emulates a virtual Xbox 360 controller (`vgamepad`) using Roll for steering and Pitch for throttle/brake.
* **Built-In Controls:**
  * **Touchpad 0 + 1 together:** Instant center calibration.
  * **Touchpads 0, 1, 2, 3:** Left Click, Right Click, Scroll Up, Scroll Down (or `A, B, X, Y` in Gamepad mode).
  * **Single-click middle button:** Pause / Resume.
  * **Double-click middle button:** Switch Air Mouse / Gamepad mode.
  * **Triple-click middle button:** Cycle 7 RGB LED colors.
  * **Hold middle button:** Smoothly dim / brighten the LED ring.

## Quick Setup
1. **Upload Board Code:** Open `halocode_board.py` in **mBlock 5** (Python tab, **Upload** mode), upload it to your HaloCode, and click **Disconnect**.
2. **Install PC Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Run PC Bridge (Windows):**
   ```bash
   python pc_bridge.py
   ```
