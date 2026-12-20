"""Find the Remote Play window and grab its picture (Windows only)."""
import ctypes
import time
import numpy as np
import win32api
import win32gui
import win32process

try:  # physical pixels, so window coordinates match the captured image
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass


TERMINALS = {"windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe",
             "conhost.exe", "openconsole.exe", "code.exe", "mintty.exe"}


def _exe(hwnd):
    try:
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        h = win32api.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        return win32process.GetModuleFileNameEx(h, None).rsplit("\\", 1)[-1].lower()
    except Exception:
        return ""


def find_window(title_part="Xbox"):
    """Client-area rectangle (left, top, right, bottom) of the first visible window
    whose title contains title_part (case-insensitive). Terminals and editors are
    skipped, so the window running this script is never picked."""
    found = []

    def cb(hwnd, _):
        t = win32gui.GetWindowText(hwnd)
        if (win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd)
                and title_part.lower() in t.lower() and _exe(hwnd) not in TERMINALS):
            found.append((hwnd, t))
    win32gui.EnumWindows(cb, None)
    if not found:
        # Full-screen Store apps (the Xbox app's ApplicationFrameWindow) can be left out
        # of EnumWindows; they still show up as the foreground window.
        print(f"waiting up to 30 s for a window titled '*{title_part}*': click into it")
        for _ in range(300):
            h = win32gui.GetForegroundWindow()
            t = win32gui.GetWindowText(h)
            if title_part.lower() in t.lower() and _exe(h) not in TERMINALS:
                found.append((h, t))
                break
            time.sleep(0.1)
    if not found:
        names = []
        win32gui.EnumWindows(lambda h, _: names.append(win32gui.GetWindowText(h))
                             if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h)
                             else None, None)
        raise SystemExit(f"no visible window with '{title_part}' in its title. "
                         f"Open windows: {names}. Use --title or --region.")
    hwnd, title = found[0]
    l, t, r, b = win32gui.GetClientRect(hwnd)
    x0, y0 = win32gui.ClientToScreen(hwnd, (l, t))
    x1, y1 = win32gui.ClientToScreen(hwnd, (r, b))
    return title, (x0, y0, x1, y1), hwnd


class Grabber:
    """grab() -> BGR uint8 frame of region. mss by default; kind="dxcam" is faster
    but hangs on startup on some machines."""

    def __init__(self, region, kind="mss"):
        self.region = region
        self.last = None
        self.kind = None
        if kind == "dxcam":
            try:
                import dxcam
                self.cam = dxcam.create(output_color="BGR")
                self.kind = "dxcam"
            except Exception:
                pass
        if self.kind is None:
            import mss
            self.sct = mss.mss()
            l, t, r, b = region
            self.box = {"left": l, "top": t, "width": r - l, "height": b - t}
            self.kind = "mss"

    def grab(self):
        if self.kind == "dxcam":
            f = self.cam.grab(region=self.region)
            if f is None:          # no new frame since the last call
                return self.last
        else:
            f = np.ascontiguousarray(np.asarray(self.sct.grab(self.box))[:, :, :3])
        self.last = f
        return f
