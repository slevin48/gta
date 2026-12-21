"""A stand-in for the console, to test pad_test.py and record.py without Remote Play.

Opens a window titled "XBOX (simulated)" with a top-down car on a grid. It reads the
controllers like the console does: only the controller assigned to the player drives.
"Press A" assigns the first controller that presses A. If that controller disconnects,
the game stops on "CONTROLLER DISCONNECTED" until a connected controller presses A.

  python fake_console.py                    # runs until closed (Esc) or --seconds
  python fake_console.py --seconds 40 --log sim.csv

--log writes one row per tick: epoch, t, player slot, lx, rt, lt, speed, heading, x, y, screen,
so a test can check what the car did. What it does not simulate: Remote Play itself,
which may not forward a second controller the way this does.
"""
import argparse, csv, math, time
import numpy as np
import cv2
import XInput

W, H, TITLE = 960, 540, "XBOX (simulated)"
A_BIT = 0x1000   # XINPUT_GAMEPAD_A


def pads():
    """{slot: (lx, rt, lt, a_pressed)} for each connected controller."""
    out = {}
    for i, ok in enumerate(XInput.get_connected()):
        if ok:
            s = XInput.get_state(i)
            (lx, _), _ = XInput.get_thumb_values(s)
            lt, rt = XInput.get_trigger_values(s)
            out[i] = (lx, rt, lt, bool(s.Gamepad.wButtons & A_BIT))
    return out


def draw(x, y, heading, speed, screen, player, connected, trail=()):
    img = np.full((H, W, 3), (40, 44, 52), np.uint8)
    ox, oy = int(-x) % 60, int(y) % 60           # grid scrolls under the car
    for gx in range(ox, W, 60):
        cv2.line(img, (gx, 0), (gx, H), (70, 74, 84), 1)
    for gy in range(oy, H, 60):
        cv2.line(img, (0, gy), (W, gy), (70, 74, 84), 1)
    c, s = math.cos(heading), math.sin(heading)
    pts = np.array([[-14, -24], [14, -24], [14, 24], [-14, 24]], float)
    rot = np.array([[c, -s], [s, c]])
    body = (pts @ rot.T + [W / 2, H / 2]).astype(np.int32)
    cv2.fillPoly(img, [body], (60, 60, 220))
    nose = (np.array([0, -24]) @ rot.T + [W / 2, H / 2]).astype(int)
    cv2.circle(img, tuple(nose), 5, (255, 255, 255), -1)
    if len(trail) > 1:                          # map of the path driven so far, top right
        m, S = 10, 170
        cv2.rectangle(img, (W - S - m, m), (W - m, S + m), (25, 28, 34), -1)
        cv2.rectangle(img, (W - S - m, m), (W - m, S + m), (110, 110, 120), 1)
        P = np.array(trail, float)
        span = max(np.ptp(P[:, 0]), np.ptp(P[:, 1]), 200)
        Q = (P - P.min(0) - (np.ptp(P, 0) - span) / 2) / span * (S - 16)
        Q = np.c_[W - S - m + 8 + Q[:, 0], m + S - 8 - Q[:, 1]].astype(np.int32)
        cv2.polylines(img, [Q], False, (80, 200, 255), 2)
        cv2.circle(img, tuple(Q[-1]), 5, (60, 60, 220), -1)
    cv2.putText(img, f"speed {speed:5.1f}   player pad {player}   pads {connected}",
                (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (220, 220, 220), 1)
    if screen != "drive":
        img[:] = (img * 0.35).astype(np.uint8)
        msg = "CONTROLLER DISCONNECTED" if screen == "disconnected" else "PRESS A"
        cv2.putText(img, msg, (W // 2 - 230, H // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.3,
                    (255, 255, 255), 3)
        cv2.putText(img, "press A on a controller", (W // 2 - 140, H // 2 + 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 1)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="quit after this long (0: never)")
    ap.add_argument("--log", help="CSV of what the car did, one row per tick")
    a = ap.parse_args()

    cv2.namedWindow(TITLE, cv2.WINDOW_AUTOSIZE)
    cv2.moveWindow(TITLE, 40, 40)
    log = csv.writer(open(a.log, "w", newline="", buffering=1)) if a.log else None
    if log:
        log.writerow(["epoch", "t", "player", "lx", "rt", "lt", "speed", "heading", "x", "y", "screen"])
    x = y = heading = speed = 0.0
    player, screen, t0, last = None, "press_a", time.time(), time.time()
    trail = [(0.0, 0.0)]
    while True:
        now = time.time(); dt = now - last; last = now
        p = pads()
        if player is not None and player not in p:
            print(f"{now - t0:5.1f}s player pad {player} disconnected")
            player, screen = None, "disconnected"
        if player is None:
            for slot, (_, _, _, a_btn) in p.items():
                if a_btn:
                    player, screen = slot, "drive"
                    print(f"{now - t0:5.1f}s pad {slot} pressed A: it is now the player pad")
                    break
        lx, rt, lt = p[player][:3] if player is not None and screen == "drive" else (0, 0, 0)
        speed += (rt * 60 - lt * 80 - speed * 0.6) * dt           # throttle, brake, drag
        heading += lx * speed * 0.012 * dt
        x += math.sin(heading) * speed * dt * 4
        y += math.cos(heading) * speed * dt * 4
        if math.hypot(x - trail[-1][0], y - trail[-1][1]) > 4:
            trail.append((x, y))
        if log:
            log.writerow([f"{now:.3f}", f"{now - t0:.2f}", player, f"{lx:.2f}", f"{rt:.2f}", f"{lt:.2f}",
                          f"{speed:.2f}", f"{heading:.3f}", f"{x:.1f}", f"{y:.1f}", screen])
        cv2.imshow(TITLE, draw(x, y, heading, speed, screen, player, sorted(p), trail))
        if cv2.waitKey(16) == 27 or (a.seconds and now - t0 > a.seconds):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
