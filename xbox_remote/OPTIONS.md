# Recorder: two options to decide between

Status 2026-12-19: `record.py` implements option A. Nothing is decided; to investigate on the console.

## Option A: read the real controller directly (what `record.py` does today)

```
real pad ──USB/BT──> PC ──> Remote Play ──> console       (you drive)
            └─ XInput poll in Python ──> log.csv          (recorded alongside)
model ──> vgamepad virtual pad ──> Remote Play ──> console (model drives, separate run)
```

- **For:** simplest. Nothing sits between you and the game while recording, so it adds no input lag
  and can't break your driving.
- **Against:**
  - Recording and driving use two different paths into the console. A model trained on what the
    real pad sent is then tested through the virtual pad, so a difference (deadzones, Remote Play
    treating the two pads differently) only shows up at drive time.
  - No takeover: when the model drives, the real pad must be unplugged or ignored. Correcting the
    model mid-run means stopping it.
  - Remote Play may listen only to the first pad, so switching from recording to driving means
    unplugging the real controller.

## Option B: pass-through (the plan in the "Adapting slevin48/gta" doc)

```
real pad ──> Python (XInput) ──┬──> log.csv
                               └──> vgamepad virtual pad ──> Remote Play ──> console
model ────────────────────────────┘ (a key switches who feeds the virtual pad)
HidHide hides the real pad from the Remote Play client, so it only sees the virtual one.
```

- **For:**
  - One path into the console for both human and model: what is recorded is exactly what the
    console received.
  - Takeover switch: one button hands control from model to human and back mid-run. Each takeover
    is logged and becomes training data (DAgger-style correction).
  - The go/no-go test ("does the console accept a virtual pad?") is the first thing tested, before
    any data is recorded.
- **Against:**
  - More moving parts: HidHide (driver), vgamepad on ViGEmBus (driver no longer maintained), and a
    Python loop between your hands and the car.
  - Adds latency to human driving (one poll + one virtual-pad update, a few ms at 250 Hz polling;
    to measure). If the loop crashes, you lose control until the real pad is unhidden.

## To check on the console before choosing

1. **Virtual pad accepted?** Run `pad_test.py` with Remote Play open. If the Xbox app ignores the
   virtual pad, try Remote Play in the browser, then Greenlight. If none accept it, option B is out
   and so is model driving; only option A recording works.
2. **Driving camera.** One guide says GTA VI has no bonnet/first-person driving camera, only
   third-person Near/Medium/Far (the plan recommends Medium). The README here says bonnet camera:
   check which views exist and fix the README.
3. **Minimap.** Settings > UI > Navigation: can the minimap be always on at a fixed size, with GPS
   route on? Does it rotate with the camera and zoom with speed? Either way, the recorder should also
   save a full-resolution minimap crop (today it only saves the whole frame at 320x180, where the
   minimap is unreadable).
4. **Latency.** Time from a virtual input to the first changed frame in the Remote Play window.

## Changes either way

- Save the minimap crop at full resolution next to the road view (needed for GPS following).
- Fix the camera note in README.md after check 2.
- Store session metadata: vehicle, weather, time of day, route, measured latency.
