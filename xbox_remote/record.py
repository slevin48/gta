"""Record (frame, controller) pairs from Xbox Remote Play on a Windows PC.

Play GTA through Remote Play (Xbox app or xbox.com/play in Edge/Chrome) with the
controller plugged into this PC. Every tick this grabs the Remote Play window and
reads the controller, so each frame gets the steering/throttle/brake you were applying.

  python record.py                         # window title contains "Xbox", 20 fps
  python record.py --title "Cloud Gaming" --fps 30 --size 320x180
  python record.py --legacy                # old format: 160x120 gray + 9-class one-hot

F9 pauses/resumes, F10 stops. Output, in --out/<session>/:
  chunk-0001.npz   frames (N,H,W,3) uint8 BGR, controls (N,7) float32 [lx ly rx ry lt rt buttons], t (N,)
  log.csv          one row per frame: t, chunk, index, the 7 controls
  (--legacy) training_data-1.npy ...  object array of [img, onehot], readable by 2_balance_data
"""
import argparse, csv, os, sys, threading, time, datetime
import numpy as np
import cv2
import win32api
import win32gui
from window import find_window, Grabber
from pad import first_pad, read, FIELDS
from legacy import to_onehot

VK_F9, VK_F10 = 0x78, 0x79


def pressed(vk):
    return win32api.GetAsyncKeyState(vk) & 1   # pressed since last call


def save(path, legacy, frames, ctrls, ts, onehots):
    if legacy:
        data = np.empty(len(frames), dtype=object)
        for i, (f, o) in enumerate(zip(frames, onehots)):
            data[i] = [f, o]
        np.save(path, data, allow_pickle=True)
    else:
        np.savez_compressed(path, frames=np.stack(frames),
                            controls=np.asarray(ctrls, np.float32), t=np.asarray(ts))
    print("saved", path, len(frames))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # window titles may hold symbols
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="Xbox", help="part of the Remote Play window title")
    ap.add_argument("--region", help="l,t,r,b in screen pixels instead of --title")
    ap.add_argument("--fps", type=float, default=20)
    ap.add_argument("--size", default="320x180", help="saved frame size WxH")
    ap.add_argument("--chunk", type=int, default=500)
    ap.add_argument("--out", default="training_data")
    ap.add_argument("--legacy", action="store_true")
    ap.add_argument("--capture", default="mss", choices=["mss", "dxcam"])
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
    print("F9 pause/resume, F10 stop. Recording pauses by itself while the game window"
          " is not in front. Starting in 3 s.")
    time.sleep(3)

    log = open(os.path.join(session, "log.csv"), "w", newline="")
    w = csv.writer(log)
    w.writerow(["t", "chunk", "index"] + FIELDS)
    frames, ctrls, ts, hots, n, paused = [], [], [], [], 1, False
    period, nxt, t0, count = 1 / a.fps, time.perf_counter(), time.perf_counter(), 0
    away = False
    pressed(VK_F9), pressed(VK_F10)
    while True:
        if pressed(VK_F10):
            break
        if pressed(VK_F9):
            paused = not paused
            print("paused" if paused else "recording")
        if hwnd is not None and (win32gui.GetForegroundWindow() != hwnd) != away:
            away = not away
            print("game window not in front: paused" if away else "game window back: recording")
        if not paused and not away:
            f = grab.grab()
            c = read(pad)
            if f is not None:
                img = cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA)
                if a.legacy:
                    img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                t = time.time()
                row = [c[k] for k in FIELDS]
                frames.append(img); ctrls.append(row); ts.append(t); hots.append(to_onehot(c))
                w.writerow([f"{t:.3f}", n, len(frames) - 1] + [f"{v:.4f}" for v in row])
                count += 1
                if len(frames) == a.chunk:
                    name = f"training_data-{n}.npy" if a.legacy else f"chunk-{n:04d}.npz"
                    threading.Thread(target=save, args=(os.path.join(session, name), a.legacy,
                                     frames, ctrls, ts, hots)).start()
                    frames, ctrls, ts, hots, n = [], [], [], [], n + 1
                if count % 100 == 0:
                    print(f"{count} frames, {count / (time.perf_counter() - t0):.1f} fps, "
                          f"steer {c['lx']:+.2f} gas {c['rt']:.2f} brake {c['lt']:.2f}")
        nxt += period
        time.sleep(max(0, nxt - time.perf_counter()))
        if nxt < time.perf_counter() - 1:
            nxt = time.perf_counter()   # fell behind: don't try to catch up
    if frames:
        name = f"training_data-{n}.npy" if a.legacy else f"chunk-{n:04d}.npz"
        save(os.path.join(session, name), a.legacy, frames, ctrls, ts, hots)
    log.close()
    print("done:", count, "frames in", session)


if __name__ == "__main__":
    main()
