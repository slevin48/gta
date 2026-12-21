"""Check that a virtual controller reaches the console through Remote Play.

Start Remote Play, sit in a car in GTA, then run this. It creates a virtual Xbox 360
pad, gives you time to switch to the Remote Play window, presses A a few times so the
pad claims the player slot, then steers left and right and accelerates.

GTA follows only the controller of the signed-in player, so with the real controller on,
the virtual pad is ignored. Turn the real controller off (hold the Xbox button) during
the countdown: GTA shows "controller disconnected" and the A presses dismiss it.

  python pad_test.py              # 15 s to get ready, A x3, 8 s of driving
  python pad_test.py --wait 30
  python pad_test.py --no-press   # skip the A presses

Ctrl+C stops it; the pad is released either way.
"""
import argparse, time, math
import vgamepad as vg

ap = argparse.ArgumentParser()
ap.add_argument("--wait", type=float, default=15, help="seconds to get ready")
ap.add_argument("--no-press", action="store_true", help="don't press A before driving")
a = ap.parse_args()

g = vg.VX360Gamepad()
print(f"virtual pad created. In the next {a.wait:.0f} s: turn the real controller off "
      "(hold its Xbox button), then click into the Remote Play window.")
try:
    for left in range(int(a.wait), 0, -1):
        print(f"  {left}", end="\r", flush=True)
        time.sleep(1)
    if not a.no_press:
        print("pressing A x3 to claim the player slot")
        for _ in range(3):
            g.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A); g.update(); time.sleep(0.15)
            g.release_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A); g.update(); time.sleep(0.6)
    print("driving: steering left/right for 8 s, throttle from 3 s")
    t0 = time.time()
    while time.time() - t0 < 8:
        t = time.time() - t0
        g.left_joystick_float(x_value_float=math.sin(t * 2), y_value_float=0.0)
        g.right_trigger_float(value_float=0.6 if t > 3 else 0.0)
        g.update()
        time.sleep(1 / 60)
finally:
    g.reset(); g.update()
    print("released")
