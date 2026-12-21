"""Record (frame, controller) pairs from Xbox Remote Play on a Windows PC.

Play GTA through Remote Play (Xbox app or xbox.com/play in Edge/Chrome) with the
controller plugged into this PC. Every tick this grabs the Remote Play window and
reads the controller, so each frame gets the steering/throttle/brake you were applying.

  python record.py                         # window title contains "Xbox", 15 fps
  python record.py --title "Cloud Gaming" --fps 30 --size 320x180
  python record.py --legacy                # old format: 160x120 gray + 9-class one-hot

F9 pauses/resumes, F10 stops. Recording also pauses while the game window is not in
front, and when Start is pressed on the pad (GTA's pause menu) until Start or F9.
Output, in --out/<session>/:
  chunk-0001.npz   frames (N,H,W,3) uint8 BGR, controls (N,7) float32 [lx ly rx ry lt rt buttons],
                   t (N,), segment (N,) int: +1 after every pause, so frames of different
                   segments are not consecutive even when they sit next to each other
  log.csv          one row per frame: t, chunk, index, segment, the 7 controls
  meta.json        camera, window, size, fps, capture; frame and segment counts at the end
  (--legacy) training_data-1.npy ...  object array of [img, onehot], readable by 2_balance_data
"""
import argparse, csv, json, os, sys, threading, time, datetime
import numpy as np
import cv2
import win32api
import win32gui
from window import find_window, Grabber
from pad import first_pad, read, FIELDS, BUTTONS
from legacy import to_onehot

VK_F9, VK_F10 = 0x78, 0x79
START = 1 << BUTTONS.index("START")
SETTLE = 1.0   # seconds skipped after each resume (seen in a real session: 0.8 s of menu fade)


def pressed(vk):
    return win32api.GetAsyncKeyState(vk) & 1   # pressed since last call


def save(path, legacy, frames, ctrls, ts, segs, onehots):
    if legacy:
        data = np.empty(len(frames), dtype=object)
        for i, (f, o) in enumerate(zip(frames, onehots)):
            data[i] = [f, o]
        np.save(path, data, allow_pickle=True)
    else:
        np.savez_compressed(path, frames=np.stack(frames),
                            controls=np.asarray(ctrls, np.float32), t=np.asarray(ts),
                            segment=np.asarray(segs, np.int32))
    print("saved", path, len(frames))


def top(h):
    """Root owner window, so a child or popup of the game window counts as the game."""
    return win32gui.GetAncestor(h, 3) or h   # GA_ROOTOWNER


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # window titles may hold symbols
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="Xbox", help="part of the Remote Play window title")
    ap.add_argument("--region", help="l,t,r,b in screen pixels instead of --title")
    ap.add_argument("--fps", type=float, default=15,
                    help="mss reaches about 15 fps on a 1920x1080 window; more in a smaller one")
    ap.add_argument("--size", default="320x180", help="saved frame size WxH")
    ap.add_argument("--chunk", type=int, default=500)
    ap.add_argument("--out", default="training_data")
    ap.add_argument("--legacy", action="store_true")
    ap.add_argument("--capture", default="mss", choices=["mss", "dxcam"])
    ap.add_argument("--camera", default="third-person near",
                    help="GTA driving camera, saved in meta.json; keep it the same across sessions")
    ap.add_argument("--note", default="", help="free text for meta.json: vehicle, weather, route...")
    a = ap.parse_args()

    if a.region:
        region, title, hwnd = tuple(int(v) for v in a.region.split(",")), "region", None
    else:
        title, region, hwnd = find_window(a.title)
    W, H = (160, 120) if a.legacy else map(int, a.size.split("x"))
    grab, pad = Grabber(region, a.capture), first_pad()
    session = os.path.join(a.out, datetime.datetime.now().strftime("xbox_%Y-%m-%d_%H%M%S"))
    os.makedirs(session, exist_ok=True)
    print(f"window '{title}' {region}, capture {grab.kind}, pad {pad}, -> {session}")
    meta = {"start": datetime.datetime.now().isoformat(timespec="seconds"), "window": title,
            "region": list(region), "size": [W, H], "fps": a.fps, "capture": grab.kind,
            "camera": a.camera, "note": a.note, "legacy": a.legacy}

    def write_meta():
        with open(os.path.join(session, "meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2, ensure_ascii=False)
    write_meta()
    print("F9 pause/resume, F10 stop. Recording pauses by itself while the game window"
          " is not in front, and while GTA's menu is open (Start). Starting in 3 s.")
    time.sleep(3)

    log = open(os.path.join(session, "log.csv"), "w", newline="")
    w = csv.writer(log)
    w.writerow(["t", "chunk", "index", "segment"] + FIELDS)
    frames, ctrls, ts, segs, hots, n, paused = [], [], [], [], [], 1, False
    period, nxt, count = 1 / a.fps, time.perf_counter(), 0
    away, seg, was_on = False, 0, False
    menu, start_was, closing = False, False, False   # Start opens GTA's pause menu: skip it
    want_was, settle_until, lost = False, 0.0, False
    active, last = 0.0, time.perf_counter()   # time spent recording, for the fps readout
    pressed(VK_F9), pressed(VK_F10)
    while True:
        if pressed(VK_F10):
            break
        c = read(pad)
        if (c is None) != lost:
            lost = c is None
            print("controller disconnected: paused" if lost else "controller back: recording")
        if lost:
            c = {k: 0.0 for k in FIELDS}
        start = bool(int(c["buttons"]) & START)
        if start and not start_was:
            if not menu:
                menu, closing = True, False
                print("Start pressed: paused for the game menu (Start again or F9 to resume)")
            else:
                closing = True               # resume once Start is released
        if menu and closing and not start:
            menu = False
            print("menu closed: recording")
        start_was = start
        if pressed(VK_F9):
            if menu:                     # menu closed with B: F9 resumes
                menu = False
                print("recording")
            else:
                paused = not paused
                print("paused" if paused else "recording")
        if hwnd is not None and (top(win32gui.GetForegroundWindow()) != top(hwnd)) != away:
            away = not away
            print("game window not in front: paused" if away else "game window back: recording")
        want = not paused and not away and not menu and not lost
        now = time.perf_counter()
        if want and not want_was:
            # After any resume the screen lags: the menu blur fades out, the Xbox app
            # repaints and shows its "click to continue" overlay. Skip that second.
            settle_until = now + SETTLE
        want_was = want
        on = want and now >= settle_until
        if was_on:
            active += now - last
        last = now
        if on and not was_on and count:
            seg += 1                     # resuming after a pause: a new segment
        was_on = on
        if on:
            f = grab.grab()
            if f is not None:
                img = cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA)
                if a.legacy:
                    img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                t = time.time()
                row = [c[k] for k in FIELDS]
                frames.append(img); ctrls.append(row); ts.append(t); segs.append(seg)
                hots.append(to_onehot(c))
                w.writerow([f"{t:.3f}", n, len(frames) - 1, seg] + [f"{v:.4f}" for v in row])
                count += 1
                if len(frames) == a.chunk:
                    name = f"training_data-{n}.npy" if a.legacy else f"chunk-{n:04d}.npz"
                    threading.Thread(target=save, args=(os.path.join(session, name), a.legacy,
                                     frames, ctrls, ts, segs, hots)).start()
                    frames, ctrls, ts, segs, hots, n = [], [], [], [], [], n + 1
                if count % 100 == 0:
                    print(f"{count} frames, {count / max(active, 1e-6):.1f} fps, "
                          f"steer {c['lx']:+.2f} gas {c['rt']:.2f} brake {c['lt']:.2f}")
        nxt += period
        time.sleep(max(0, nxt - time.perf_counter()))
        if nxt < time.perf_counter() - 1:
            nxt = time.perf_counter()   # fell behind: don't try to catch up
    if frames:
        name = f"training_data-{n}.npy" if a.legacy else f"chunk-{n:04d}.npz"
        save(os.path.join(session, name), a.legacy, frames, ctrls, ts, segs, hots)
    log.close()
    meta.update(end=datetime.datetime.now().isoformat(timespec="seconds"), frames=count,
                segments=seg + 1 if count else 0, recorded_s=round(active, 1),
                measured_fps=round(count / max(active, 1e-6), 1))
    write_meta()
    print("done:", count, "frames in", session)


if __name__ == "__main__":
    main()
