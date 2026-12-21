"""Read the Xbox controller plugged into the PC (XInput)."""
import XInput

BUTTONS = ["A", "B", "X", "Y", "LEFT_SHOULDER", "RIGHT_SHOULDER", "BACK", "START",
           "LEFT_THUMB", "RIGHT_THUMB", "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"]
FIELDS = ["lx", "ly", "rx", "ry", "lt", "rt", "buttons"]


def first_pad():
    for i, ok in enumerate(XInput.get_connected()):
        if ok:
            return i
    raise SystemExit("no controller connected to this PC")


def read(i):
    """dict: sticks -1..1 (deadzone applied), triggers 0..1, buttons as a bitmask
    in BUTTONS order. In GTA: steering = lx, throttle = rt, brake/reverse = lt.
    None if the controller is disconnected (turned off, Bluetooth dropped)."""
    try:
        s = XInput.get_state(i)
    except XInput.XInputNotConnectedError:
        return None
    (lx, ly), (rx, ry) = XInput.get_thumb_values(s)
    lt, rt = XInput.get_trigger_values(s)
    b = XInput.get_button_values(s)
    mask = sum(1 << k for k, n in enumerate(BUTTONS) if b.get(n))
    return {"lx": lx, "ly": ly, "rx": rx, "ry": ry, "lt": lt, "rt": rt, "buttons": mask}
