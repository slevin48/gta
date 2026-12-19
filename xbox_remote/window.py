"""Find the Remote Play window and grab its picture (Windows only)."""
import ctypes
import numpy as np
import win32gui

try:  # physical pixels, so window coordinates match the captured image
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass


def find_window(title_part="Xbox"):
    """Client-area rectangle (left, top, right, bottom) of the first visible window
    whose title contains title_part (case-insensitive)."""
    found = []

    def cb(hwnd, _):
        t = win32gui.GetWindowText(hwnd)
        if win32gui.IsWindowVisible(hwnd) and title_part.lower() in t.lower():
            found.append((hwnd, t))
    win32gui.EnumWindows(cb, None)
    if not found:
        raise SystemExit(f"no visible window with '{title_part}' in its title")
    hwnd, title = found[0]
    l, t, r, b = win32gui.GetClientRect(hwnd)
    x0, y0 = win32gui.ClientToScreen(hwnd, (l, t))
    x1, y1 = win32gui.ClientToScreen(hwnd, (r, b))
    return title, (x0, y0, x1, y1)


class Grabber:
    """grab() -> BGR uint8 frame of region. dxcam if installed (fast), else mss."""

    def __init__(self, region):
        self.region = region
        self.last = None
        try:
            import dxcam
            self.cam = dxcam.create(output_color="BGR")
            self.kind = "dxcam"
        except Exception:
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
            f = np.asarray(self.sct.grab(self.box))[:, :, :3]
        self.last = f
        return f
