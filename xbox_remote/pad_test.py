"""Check that a virtual controller reaches the console through Remote Play.

Start Remote Play, sit in a car in GTA, then run this: the car should steer left,
right, then accelerate for a second. Ctrl+C stops it. If nothing happens, unplug the
real controller (Remote Play may only listen to the first pad) and try again.
"""
import time, math
import vgamepad as vg

g = vg.VX360Gamepad()
print("virtual pad created; switch to the Remote Play window within 5 s")
time.sleep(5)
try:
    t0 = time.time()
    while time.time() - t0 < 6:
        g.left_joystick_float(x_value_float=math.sin((time.time() - t0) * 2), y_value_float=0.0)
        g.right_trigger_float(value_float=0.6 if time.time() - t0 > 4 else 0.0)
        g.update()
        time.sleep(1 / 60)
finally:
    g.reset(); g.update()
    print("released")
