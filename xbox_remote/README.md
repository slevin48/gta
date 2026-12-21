# Xbox Series X|S: record and drive through Remote Play

The PS4 version of this project grabbed the PS4 Remote Play window and used PS4Macro for
the pad. On Xbox the same idea is simpler, because the controller is plugged into the PC:

```
Xbox Series S --(Remote Play)--> Windows PC window --(dxcam/mss)--> frames
real controller --(USB/BT, XInput)--> PC --(Remote Play)--> console    (recorded)
model --(vgamepad virtual pad)--> PC --(Remote Play)--> console        (driving)
```

## Setup (Windows)

1. On the console: Settings > Devices & connections > Remote features > enable remote features.
   Sign in to the same account in the Xbox app on the PC (or xbox.com/play in Edge/Chrome).
2. `pip install -r requirements.txt` (vgamepad installs the ViGEmBus driver; only `pad_test.py` needs it).
3. Start Remote Play and put the window where it stays fully visible (dxcam/mss grab the screen,
   so nothing may cover it). In GTA, use the third-person driving camera (cars have no
   first-person view in GTA VI) and keep the same distance, e.g. Near, for every session:
   pass it as `--camera` so it is saved in the session's `meta.json`.

## Record

```
python record.py                 # window title contains "Xbox", 15 fps, 320x180 colour
python record.py --camera "third-person near" --note "Infernus, night, downtown loop"
python record.py --title "Cloud Gaming" --fps 20   # smaller window: mss keeps up
python record.py --legacy        # 160x120 gray + 9-class ZQSD one-hot, like 1_collect_data
```

F9 pauses and resumes, F10 stops. Recording also pauses by itself whenever the Remote Play
window is not in front (alt-tab, terminal), and when you press Start on the pad, so GTA's pause
menu is not recorded: press Start again to resume, or F9 if you closed the menu with B. After
every resume the first second is skipped, while the menu blur fades and the Xbox app repaints. If the full-screen
Xbox app is not found by title, the recorder waits for you to click into it. Capture uses mss
(about 15 fps at 1920x1080, more in a smaller window); `--capture dxcam` is faster but hung on
startup on our PC. Each session goes into `training_data/xbox_<date>/`:
`chunk-0001.npz` (frames, controls `[lx ly rx ry lt rt buttons]`, timestamps, segment),
`log.csv` (one row per frame) and `meta.json` (camera, window, size, fps, note, frame count).
`segment` goes up by one each time recording resumes after a pause: frames in different
segments are not consecutive, so don't build training sequences across a segment change. With `--legacy` the chunks are `training_data-N.npy`, which
`2_balance_data/balance_data.py` and the old training scripts read unchanged.

GTA controls on the pad: steering = left stick X (`lx`), throttle = RT (`rt`), brake/reverse = LT (`lt`).
`legacy.py` turns them into the old classes (thresholds: |lx| > 0.3, trigger > 0.2).

## Drive (next step)

A model drives by writing its outputs to a virtual Xbox 360 pad (vgamepad, on the ViGEmBus
driver) every frame. `pad_test.py` checks that this reaches the game:

```
python pad_test.py              # 15 s to get ready, presses A x3, then 8 s of steering + throttle
```

GTA follows only the controller of the signed-in player, so with the real controller on, the virtual
pad is ignored: it is a second controller nobody uses. During the countdown, turn the real controller
off (hold its Xbox button). GTA shows "controller disconnected", and the A presses make the virtual
pad the player's controller. Turn the real controller back on afterwards. Not confirmed yet: whether
Remote Play in the Xbox app forwards the virtual pad (if not, try xbox.com/play in a browser).

### Test without the console

`fake_console.py` stands in for the console: a window titled "XBOX (simulated)" with a top-down car
and a map of the path driven. It reads the controllers the way the console does: the first pad to
press A becomes the player's, and if that pad disconnects, the game stops on "CONTROLLER
DISCONNECTED" until a pad presses A. `pad_test.py` and `record.py` run against it unchanged.

```
python fake_console.py --log sim.csv     # Esc closes it; sim.csv: what the car did, per tick
```

![fake_console.py driven by a virtual pad](../img/fake_console.gif)
*A virtual pad presses A to take the player slot, then drives: straight, right, left, right, brake.
Tested this way: with another pad holding the player slot, `pad_test.py`'s pad is ignored (what
happened in GTA); once that pad disconnects, its A press takes over and the car drives, while
`record.py` records the frames and the virtual pad's inputs.*

`record.py` pauses when its controller disconnects (turned off, Bluetooth dropped) and resumes
when it is back; before, it crashed and lost the chunk in progress.

## Screenshots

### First recording sessions (2026-12-20)

![Pulling jeanclawd's xbox-series branch](../img/slides/slide02_1.png)
*Fetching jeanclawd's `xbox-series` branch to try the recorder.*

![Recorder waits for the Xbox window](../img/slides/slide03_1.png)
*Windows leaves the full-screen Xbox app out of its normal window list, so the recorder now waits up to 30 s for you to click into a window titled "XBOX".*

![First session review](../img/slides/slide04_1.png)
*First session: 1717 frames at 14.7 fps, but only the first ~900 show the game. The rest show the terminal, which led to the auto-pause when the game window is not in front.*

![record.py console output](../img/slides/slide05_1.png)
*Second session in the console: about 14 fps with mss at 1920x1080, auto-pause when the window lost focus, chunks saved to `training_data/xbox_<date>/`.*

![Second session review](../img/slides/slide06_1.png)
*Second session: 508 frames with no gaps, trimmed to 487 after cutting the pause menu. This led to pausing on Start.*

![Start-button pause test: frames around each resume](../img/slides/start_pause_test.jpg)
*Start-button pause tested in the game (499 frames, 3 segments). No menu frames were recorded, but the
frames right after each resume were bad. Top row, resuming with Start: the menu blur takes about 0.8 s to
fade out (frames 126 onwards, segment 1). Middle row, resuming after switching back from the terminal: the
first frame is still the terminal (260), then the Xbox app's "click to continue" overlay (261). Bottom row:
the first and last frames, all clean. This led to skipping the first second after every resume.*

### GTA VI settings

![Control scheme, land/water vehicles](../img/slides/slide08_1.png)
*Driving controls: left stick turns (`lx`), RT accelerates (`rt`), LT brakes/reverses (`lt`), A is the handbrake.*

![Control scheme, alternate layout](../img/slides/slide09_1.png)
*Same driving controls in another layout: here the D-pad has cellphone, indicators and objective/minimap instead.*

![Camera settings](../img/slides/slide11_1.png)
*Camera: vehicle height Medium, driver follow speed 10, follow delay 0. Keep these the same in every session.*

![UI settings, minimap](../img/slides/slide10_1.png)
*Minimap set to Dynamic, with the GPS route on. The minimap is one of the few on-screen sources of position.*

![Gameplay settings, Auto Drive](../img/slides/slide07_1.png)
*Gameplay: Auto Drive is set to Restricted (only available in safe scenarios). It drives to the set destination and works only in the cinematic camera, so it is a possible source of driving examples (see #5).*

## Notes

- GTA VI has no PC version, so there is no ScriptHook: speed and position have to be read from the
  picture (speedometer, minimap).
- Single player only. Automated input in GTA Online risks a ban.
- Recording tested on a Series S through the Xbox app (full screen, Bluetooth pad). `pad_test.py`
  (virtual pad through Remote Play) is not tested yet.
