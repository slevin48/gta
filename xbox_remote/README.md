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
   so nothing may cover it). In GTA, use the bonnet or first-person driving camera.

## Record

```
python record.py                 # window title contains "Xbox", 20 fps, 320x180 colour
python record.py --title "Cloud Gaming" --fps 30
python record.py --legacy        # 160x120 gray + 9-class ZQSD one-hot, like 1_collect_data
```

F9 pauses and resumes, F10 stops. Recording also pauses by itself whenever the Remote Play
window is not in front (alt-tab, terminal), so the frames are always the game. If the full-screen
Xbox app is not found by title, the recorder waits for you to click into it. Capture uses mss
(about 15 fps at 1920x1080, more in a smaller window); `--capture dxcam` is faster but hung on
startup on our PC. Each session goes into `training_data/xbox_<date>/`:
`chunk-0001.npz` (frames, controls `[lx ly rx ry lt rt buttons]`, timestamps) and `log.csv`
(one row per frame). With `--legacy` the chunks are `training_data-N.npy`, which
`2_balance_data/balance_data.py` and the old training scripts read unchanged.

GTA controls on the pad: steering = left stick X (`lx`), throttle = RT (`rt`), brake/reverse = LT (`lt`).
`legacy.py` turns them into the old classes (thresholds: |lx| > 0.3, trigger > 0.2).

## Drive (next step)

`python pad_test.py`: a virtual pad wiggles the steering and accelerates for a second. If the car
moves, a model can drive by writing its outputs to the same virtual pad every frame. If it doesn't,
unplug the real controller: Remote Play may listen only to the first pad.

## Notes

- GTA VI has no PC version, so there is no ScriptHook: speed and position have to be read from the
  picture (speedometer, minimap).
- Single player only. Automated input in GTA Online risks a ban.
- Written on Linux and only checked for syntax and the class mapping; first run on Windows may need fixes.
