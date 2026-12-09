# HaloCode Studio & Wheel

A dark Windows dashboard for a stock-firmware Makeblock HaloCode. It reads the existing eight-field serial stream and keeps the board protocol unchanged.

## Setup

1. Upload `halocode_board.py` to the HaloCode using mBlock 5, then disconnect mBlock.
2. Install Python 3.10+ and the virtual gamepad driver (ViGEmBus).
3. Run `python -m pip install -r requirements.txt`.
4. Run `python app.py`.

## Controls

- Air Mouse: yaw and pitch point; touchpads 0/1 click, 2/3 scroll. `C` recenters.
- Steering Wheel: roll steers; pitch or touchpads 0/1 control gas and brake; 2/3 shift, center button handbrake.
- Gamepad: tilt drives the left stick; touchpads 0–3 map A/B/X/Y.
- Center button: single click pauses, double click cycles modes, triple click cycles preview color, hold adjusts preview brightness.
- The dashboard reconnects to CH340/USB serial automatically. `joy.cpl`, mini HUD, tray mode and `config.json` settings are included.

The board firmware emits `yaw,pitch,roll,btn,t0,t1,t2,t3` at 115200 baud. Its stream is telemetry only, so the color and brightness controls affect the dashboard's 12-LED preview; they do not send commands to the physical board LEDs.
