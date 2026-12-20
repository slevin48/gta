"""Browse the recorded driving datasets in the web browser.

    python dataset_browser/app.py            # then open http://localhost:8048
    python dataset_browser/app.py --data D:/somewhere/training_data --port 9000

Reads two formats, found in any folder given with --data (default: xbox_remote/training_data
and training_data at the root of the repo):

- Xbox sessions written by xbox_remote/record.py: a folder with chunk-NNNN.npz
  (frames, controls [lx ly rx ry lt rt buttons], t, segment) and meta.json.
- Keyboard sets written by 1_collect_data or record.py --legacy: a folder with
  training_data-N.npy, each an array of [image, 9-class one-hot].

Only numpy and opencv-python are needed (both are in requirements.txt).
"""
import argparse
import json
import re
import threading
import webbrowser
from collections import OrderedDict
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import unquote, urlparse

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_ROOTS = [REPO / "xbox_remote" / "training_data", REPO / "training_data"]
LEGACY_CLASSES = ["Z", "S", "Q", "D", "ZQ", "ZD", "SQ", "SD", "none"]


def numbered(paths, pattern):
    """Files matching pattern, sorted by the number in their name."""
    out = []
    for p in paths:
        m = re.fullmatch(pattern, p.name)
        if m:
            out.append((int(m.group(1)), p))
    return [p for _, p in sorted(out)]


class Session:
    """One recording: a list of chunk files read lazily, plus an index of all controls."""

    def __init__(self, sid, path, kind, chunks):
        self.id, self.path, self.kind, self.chunks = sid, path, kind, chunks
        self.meta = {}
        meta = path / "meta.json"
        if meta.exists():
            try:
                self.meta = json.loads(meta.read_text())
            except ValueError:
                pass
        self._index = None
        self._lock = threading.Lock()

    def summary(self):
        m = self.meta
        start = m.get("start")
        if not start:
            # xbox_2026-12-20_040605 or training_data-2021-02-15-1
            d = re.search(r"(\d{4}-\d{2}-\d{2})(?:_(\d{2})(\d{2})(\d{2}))?", self.path.name)
            if d:
                start = d.group(1) + (f"T{d.group(2)}:{d.group(3)}:{d.group(4)}" if d.group(2) else "")
        return {
            "id": self.id, "name": self.path.name, "kind": self.kind, "root": self.path.parent.name,
            "start": start, "frames": m.get("frames"), "chunks": len(self.chunks),
            "seconds": m.get("recorded_s"), "fps": m.get("measured_fps") or m.get("fps"),
            "camera": m.get("camera"), "note": m.get("note") or "", "trimmed": m.get("trimmed"),
        }

    # -- reading --------------------------------------------------------------------
    def read_chunk(self, k):
        """(frames, controls) of chunk k; frames are HxW or HxWx3 uint8 (BGR for xbox)."""
        p = self.chunks[k]
        if self.kind == "xbox":
            with np.load(p) as z:
                return z["frames"], z["controls"]
        data = np.load(p, allow_pickle=True)
        frames = np.stack([np.asarray(d[0], dtype=np.uint8) for d in data])
        return frames, np.array([d[1] for d in data], dtype=np.float32)

    def index(self):
        """Per-frame controls, timestamps and segments for the whole session (cached)."""
        with self._lock:
            if self._index is not None:
                return self._index
            controls, t, seg, starts = [], [], [], []
            n = 0
            for k, p in enumerate(self.chunks):
                starts.append(n)
                if self.kind == "xbox":
                    with np.load(p) as z:   # npz members load one by one: frames stay on disk
                        c = z["controls"]
                        t.append(z["t"] if "t" in z.files else np.full(len(c), np.nan))
                        seg.append(z["segment"] if "segment" in z.files else np.zeros(len(c), int))
                else:
                    _, c = self.read_chunk(k)
                    seg.append(np.zeros(len(c), int))
                controls.append(c)
                n += len(c)
            c = np.concatenate(controls) if controls else np.zeros((0, 7))
            t = np.concatenate(t) if t else None
            seg = np.concatenate(seg) if seg else np.zeros(0, int)
            fps = self.meta.get("measured_fps") or self.meta.get("fps")
            if t is not None and len(t) > 1 and np.isfinite(t).all():
                rel = (t - t[0]).round(3).tolist()
                if not fps:
                    fps = round((len(t) - 1) / max(t[-1] - t[0], 1e-6), 1)
            else:
                rel = None
            self._index = {
                "id": self.id, "kind": self.kind, "meta": self.meta, "summary": self.summary(),
                "frames": int(n), "chunk_starts": starts, "fps": fps or 15,
                "fields": ["lx", "ly", "rx", "ry", "lt", "rt", "buttons"] if self.kind == "xbox" else LEGACY_CLASSES,
                "controls": np.round(c, 3).tolist(), "t": rel,
                "segment": seg.astype(int).tolist(),
            }
            self._index["summary"]["frames"] = int(n)
            return self._index

    def locate(self, i):
        starts = self.index()["chunk_starts"]
        k = int(np.searchsorted(starts, i, side="right") - 1)
        return k, i - starts[k]


class Library:
    def __init__(self, roots):
        self.roots = [Path(r).resolve() for r in roots]
        self.sessions = OrderedDict()
        self._frames = OrderedDict()   # (session id, chunk) -> frames, a small LRU
        self._lock = threading.Lock()
        self.scan()

    def scan(self):
        found = []
        for root in self.roots:
            if not root.is_dir():
                continue
            # xbox_remote/training_data and training_data share a name: label by path in the repo
            label = root.relative_to(REPO).as_posix() if root.is_relative_to(REPO) else root.name
            for d in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
                files = list(d.iterdir())
                npz = numbered(files, r"chunk-(\d+)\.npz")
                npy = numbered(files, r"training_data-(\d+)\.npy")
                sid = f"{label}/{d.name}"
                old = self.sessions.get(sid)
                if npz or npy:
                    chunks = npz or npy
                    # keep the cached index while the files stay the same
                    found.append(old if old and old.chunks == chunks else
                                 Session(sid, d, "xbox" if npz else "keyboard", chunks))
        found.sort(key=lambda s: s.summary()["start"] or "", reverse=True)
        self.sessions = OrderedDict((s.id, s) for s in found)

    def frames(self, s, k):
        key = (s.id, k)
        with self._lock:
            if key in self._frames:
                self._frames.move_to_end(key)
                return self._frames[key]
        frames, _ = s.read_chunk(k)
        with self._lock:
            self._frames[key] = frames
            while len(self._frames) > 3:
                self._frames.popitem(last=False)
        return frames

    def jpeg(self, sid, i, quality=88):
        s = self.sessions[sid]
        k, j = s.locate(i)
        img = self.frames(s, k)[j]
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
        return buf.tobytes()


class Handler(BaseHTTPRequestHandler):
    lib: Library = None

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype, cache=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, code=200):
        self.send(code, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path in ("/", "/index.html"):
                return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/sessions":
                self.lib.scan()
                return self.json({"roots": [str(r) for r in self.lib.roots],
                                  "sessions": [s.summary() for s in self.lib.sessions.values()]})
            m = re.fullmatch(r"/api/session/(.+)", path)
            if m and m.group(1) in self.lib.sessions:
                return self.json(self.lib.sessions[m.group(1)].index())
            m = re.fullmatch(r"/api/frame/(.+)/(\d+)\.jpg", path)
            if m and m.group(1) in self.lib.sessions:
                return self.send(200, self.lib.jpeg(m.group(1), int(m.group(2))), "image/jpeg", cache=True)
            self.json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:   # keep serving: one bad file should not stop the browser
            self.json({"error": f"{type(e).__name__}: {e}"}, 500)


class Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", action="append", help="folder of sessions (repeatable)")
    ap.add_argument("--port", type=int, default=8048)
    ap.add_argument("--no-open", action="store_true", help="don't open the web browser")
    a = ap.parse_args()
    Handler.lib = Library(a.data or DEFAULT_ROOTS)
    n = len(Handler.lib.sessions)
    url = f"http://localhost:{a.port}"
    print(f"{n} sessions in {', '.join(str(r) for r in Handler.lib.roots)}")
    print(f"browse at {url}  (Ctrl+C stops)")
    if not a.no_open:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        Server(("127.0.0.1", a.port), Handler).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
