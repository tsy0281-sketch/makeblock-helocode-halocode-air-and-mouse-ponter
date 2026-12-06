import time
import math
import ctypes
import msvcrt
import serial
import serial.tools.list_ports
import vgamepad as vg
from pynput.mouse import Controller, Button

user32 = ctypes.windll.user32
SCREEN_W = user32.GetSystemMetrics(0)
SCREEN_H = user32.GetSystemMetrics(1)

port = next((p.device for p in serial.tools.list_ports.comports() if 'CH340' in p.description or 'USB' in p.description), None)
if not port:
    input("HaloCode not found! Plug in your USB cable and press Enter to close...")
    exit()

ser = serial.Serial(port, 115200, timeout=1)
gamepad = vg.VX360Gamepad()
mouse = Controller()

BUTTON_MAP = [
    vg.XUSB_BUTTON.XUSB_GAMEPAD_A,  # Touchpad 0 -> A
    vg.XUSB_BUTTON.XUSB_GAMEPAD_B,  # Touchpad 1 -> B
    vg.XUSB_BUTTON.XUSB_GAMEPAD_X,  # Touchpad 2 -> X
    vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,  # Touchpad 3 -> Y
]

# One-Euro Adaptive Filter for silky-smooth, zero-jitter cursor motion
class OneEuroFilter:
    def __init__(self, min_cutoff=1.2, beta=0.04, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    def alpha(self, cutoff, dt):
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def filter(self, x, t):
        if self.t_prev is None:
            self.x_prev = x
            self.t_prev = t
            return x
        dt = max(1e-4, t - self.t_prev)
        dx = (x - self.x_prev) / dt
        a_d = self.alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self.dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self.alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * self.x_prev
        self.x_prev, self.dx_prev, self.t_prev = x_hat, dx_hat, t
        return x_hat

filter_x = OneEuroFilter(min_cutoff=1.0, beta=0.05)
filter_y = OneEuroFilter(min_cutoff=1.0, beta=0.05)

mode = "MOUSE"
paused = False
invert_x = -1.0
invert_y = -1.0
prev_btn = 0
btn_down_time = 0.0
click_count = 0
last_release_time = 0.0
prev_touch = [0, 0, 0, 0]

center_yaw = 0.0
center_pitch = 0.0
center_roll = 0.0
calibrated = False
MAX_ANGLE = 38.0

def angle_diff(current, center):
    return (current - center + 180.0) % 360.0 - 180.0

def reset_outputs():
    gamepad.left_joystick_float(x_value_float=0.0, y_value_float=0.0)
    for b in BUTTON_MAP:
        gamepad.release_button(button=b)
    gamepad.update()
    if prev_touch[0]: mouse.release(Button.left)
    if prev_touch[1]: mouse.release(Button.right)

print("==========================================================")
print(f"  HALOCODE ULTIMATE AIR POINTER & WHEEL ({port})")
print("  - Touch Pad 0 + 1     : Instant Re-Center Aim")
print("  - Single-click middle : Pause / Resume")
print("  - Double-click middle : Switch Mouse / Gamepad")
print("  - Triple-click middle : Change LED Color")
print("  - Hold middle button  : Dim / Brighten LEDs")
print("  - Keys [C] [X] [F]    : Recenter / Flip X / Flip Y")
print("==========================================================")

while True:
    try:
        if msvcrt.kbhit():
            key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
            if key == 'f':
                invert_y *= -1.0
                print(f">> Flipped Up/Down! (invert_y = {invert_y})")
            elif key == 'x':
                invert_x *= -1.0
                print(f">> Flipped Left/Right! (invert_x = {invert_x})")
            elif key == 'c':
                calibrated = False
                print(">> Re-centered!")

        line = ser.readline().decode('utf-8').strip()
        parts = line.split(',')
        if len(parts) != 8:
            continue

        yaw = float(parts[0])
        pitch = float(parts[1])
        roll = float(parts[2])
        btn = int(parts[3])
        touches = [int(parts[4]), int(parts[5]), int(parts[6]), int(parts[7])]
        now = time.time()

        # Instant re-center if Touchpad 0 and Touchpad 1 are touched together!
        if not calibrated or (touches[0] == 1 and touches[1] == 1):
            center_yaw, center_pitch, center_roll = yaw, pitch, roll
            calibrated = True

        x_angle = angle_diff(yaw, center_yaw) * invert_x
        y_angle = angle_diff(pitch, center_pitch) * invert_y
        wheel_x = angle_diff(roll, center_roll)

        if prev_btn == 0 and btn == 1:
            btn_down_time = now
        elif prev_btn == 1 and btn == 0:
            if (now - btn_down_time) <= 0.35:
                click_count += 1
                last_release_time = now
        prev_btn = btn

        if click_count > 0 and (now - last_release_time) > 0.35:
            if click_count == 1:
                paused = not paused
                reset_outputs()
                print(">> PAUSED" if paused else ">> RESUMED")
            elif click_count == 2:
                mode = "CONTROLLER" if mode == "MOUSE" else "MOUSE"
                paused = False
                center_yaw, center_pitch, center_roll = yaw, pitch, roll
                reset_outputs()
                print(f">> SWITCHED TO {mode} MODE (Re-centered!)")
            elif click_count >= 3:
                print(">> Changed LED Color!")
            click_count = 0

        if paused:
            prev_touch = [0, 0, 0, 0]
            continue

        if mode == "MOUSE":
            # Anti-Slip Click Lock: freezes cursor steady while tapping Left/Right click!
            clicking = (touches[0] == 1 and prev_touch[0] == 0) or (touches[1] == 1 and prev_touch[1] == 0)
            if not clicking:
                norm_x = max(-1.0, min(1.0, x_angle / MAX_ANGLE))
                norm_y = max(-1.0, min(1.0, y_angle / MAX_ANGLE))

                # Gentle precision curve for fine control near center
                curved_x = math.copysign(abs(norm_x) ** 1.15, norm_x)
                curved_y = math.copysign(abs(norm_y) ** 1.15, norm_y)

                raw_tx = (curved_x + 1.0) / 2.0 * SCREEN_W
                raw_ty = (curved_y + 1.0) / 2.0 * SCREEN_H

                fx = filter_x.filter(raw_tx, now)
                fy = filter_y.filter(raw_ty, now)
                mouse.position = (int(fx), int(fy))

            if touches[0] == 1 and prev_touch[0] == 0: mouse.press(Button.left)
            elif touches[0] == 0 and prev_touch[0] == 1: mouse.release(Button.left)

            if touches[1] == 1 and prev_touch[1] == 0: mouse.press(Button.right)
            elif touches[1] == 0 and prev_touch[1] == 1: mouse.release(Button.right)

            if touches[2] == 1: mouse.scroll(0, 1)
            if touches[3] == 1: mouse.scroll(0, -1)

        elif mode == "CONTROLLER":
            # Uses Roll for true racing wheel steering + Pitch for gas/brake!
            steer_x = max(-1.0, min(1.0, wheel_x / 45.0))
            steer_y = max(-1.0, min(1.0, -y_angle / 45.0))
            gamepad.left_joystick_float(x_value_float=steer_x, y_value_float=steer_y)

            for i, b in enumerate(BUTTON_MAP):
                if touches[i] == 1:
                    gamepad.press_button(button=b)
                else:
                    gamepad.release_button(button=b)
            gamepad.update()

        prev_touch = touches

    except Exception:
        pass
