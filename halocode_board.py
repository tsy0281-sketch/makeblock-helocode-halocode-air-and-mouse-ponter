import halo, time, event

COLORS = [
    (0, 150, 255),   # Cyan
    (0, 255, 80),    # Green
    (180, 0, 255),   # Purple
    (255, 30, 30),   # Red
    (255, 200, 0),   # Yellow
    (255, 50, 150),  # Pink
    (255, 255, 255), # White
]

@event.start
def on_start():
    c_idx = 0
    bright = 1.0
    bright_dir = -1
    prev_b = 0
    down_t = 0
    clicks = 0
    last_rel = 0

    def update_leds():
        r, g, b_col = COLORS[c_idx]
        halo.led.show_all(int(r * bright), int(g * bright), int(b_col * bright))

    update_leds()

    while True:
        b = 1 if halo.button.is_pressed() else 0
        now = time.ticks_ms()

        if prev_b == 0 and b == 1:
            down_t = now
        elif b == 1 and time.ticks_diff(now, down_t) > 350:
            bright += bright_dir * 0.03
            if bright <= 0.05:
                bright = 0.05
                bright_dir = 1
            elif bright >= 1.0:
                bright = 1.0
                bright_dir = -1
            update_leds()
            clicks = 0
        elif prev_b == 1 and b == 0:
            if time.ticks_diff(now, down_t) <= 350:
                clicks += 1
                last_rel = now

        if clicks > 0 and time.ticks_diff(now, last_rel) > 350:
            if clicks >= 3:
                c_idx = (c_idx + 1) % len(COLORS)
                update_leds()
            clicks = 0

        prev_b = b
        yaw = halo.motion_sensor.get_yaw()
        pitch = halo.motion_sensor.get_pitch()
        roll = halo.motion_sensor.get_roll()
        t0 = 1 if halo.touchpad0.is_touched() else 0
        t1 = 1 if halo.touchpad1.is_touched() else 0
        t2 = 1 if halo.touchpad2.is_touched() else 0
        t3 = 1 if halo.touchpad3.is_touched() else 0
        print(",".join([str(yaw), str(pitch), str(roll), str(b), str(t0), str(t1), str(t2), str(t3)]))
        time.sleep(0.012)
