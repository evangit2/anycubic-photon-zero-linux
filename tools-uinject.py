#!/usr/bin/env python3
"""Inject real evdev keyboard/mouse events via /dev/uinput.

Usage:
  uinject.py click X Y [right]          warp (hyprctl) + click at global coords
  uinject.py dclick X Y             double-click at global coords
  uinject.py key [ALT|CTRL|SHIFT+]KEY   e.g. alt+c, ctrl+o, F10, Down, Return
  uinject.py type TEXT                  type ASCII text at cursor focus
  uinject.py drag X1 Y1 X2 Y2 [resize]  SUPER+drag (move window) or SUPER+RMB (resize)
"""
import ctypes, fcntl, os, struct, subprocess, sys, time

EV_SYN, EV_KEY, EV_REL = 0, 1, 2
REL_X, REL_Y = 0, 1
BTN_LEFT, BTN_RIGHT = 0x110, 0x111
KEY = {
    "esc": 1, "return": 28, "tab": 15, "backspace": 14, "space": 57,
    "up": 103, "down": 108, "left": 105, "right": 106,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64,
    "f7": 65, "f8": 66, "f9": 67, "f10": 68, "f11": 87, "f12": 88,
    "a": 30, "b": 48, "c": 46, "d": 32, "e": 18, "f": 33, "g": 34,
    "h": 35, "i": 23, "j": 36, "k": 37, "l": 38, "m": 50, "n": 49,
    "o": 24, "p": 25, "q": 16, "r": 19, "s": 31, "t": 20, "u": 22,
    "v": 47, "w": 17, "x": 45, "y": 21, "z": 44,
    "0": 11, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6,
    "6": 7, "7": 8, "8": 9, "9": 10,
    ".": 52, ",": 51, "-": 12, "_": 13, "/": 53, "\\": 43, ":": 39, ";": 39,
}
MODS = {"alt": 56, "ctrl": 29, "shift": 42, "super": 125, "meta": 125}


def _IOW(nr):
    return (1 << 30) | (ord("U") << 8) | nr | (4 << 16)


class UInput:
    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        for ev in (EV_SYN, EV_KEY, EV_REL):
            fcntl.ioctl(self.fd, _IOW(100), ev)
        for code in (REL_X, REL_Y):
            fcntl.ioctl(self.fd, _IOW(102), code)  # UI_SET_RELBIT=102
        codes = set(KEY.values()) | set(MODS.values()) | {BTN_LEFT, BTN_RIGHT}
        for c in codes:
            fcntl.ioctl(self.fd, _IOW(101), c)  # UI_SET_KEYBIT=101
        # struct uinput_user_dev: name[80], input_id(8), ff_max u32, absmin[64],absmax[64],absfuzz[64],absflat[64] (s32)
        name = b"opencode-uinput\x00".ljust(80, b"\x00")
        id_ = struct.pack("<HHHH", 3, 0x1234, 0x5678, 0x1)  # BUS_USB
        dev = name + id_ + struct.pack("<I", 0) + b"\x00" * (4 * 64 * 4)
        assert len(dev) == 80 + 8 + 4 + 1024, len(dev)
        os.write(self.fd, dev)
        fcntl.ioctl(self.fd, (ord("U") << 8) | 1)  # UI_DEV_CREATE
        time.sleep(0.35)

    def _ev(self, typ, code, val):
        os.write(self.fd, struct.pack("llHHI", 0, 0, typ, code, val))

    def sync(self):
        self._ev(EV_SYN, 0, 0)

    def key(self, code, val):
        self._ev(EV_KEY, code, val)
        self.sync()

    def close(self):
        try:
            fcntl.ioctl(self.fd, (ord("U") << 8) | 2)  # UI_DEV_DESTROY
        except OSError:
            pass
        os.close(self.fd)


def warp(x, y):
    subprocess.run(
        ["hyprctl", "eval",
         f"hl.dispatch(hl.dsp.cursor.move({{ x = {int(x)}, y = {int(y)} }}))"],
        capture_output=True)
    time.sleep(0.35)


def click(ui, button=BTN_LEFT):
    ui.key(button, 1)
    time.sleep(0.09)
    ui.key(button, 0)
    time.sleep(0.05)


def chord(ui, spec):
    parts = spec.lower().split("+")
    mods, key = parts[:-1], parts[-1]
    for m in mods:
        ui.key(MODS[m], 1)
    time.sleep(0.05)
    ui.key(KEY[key], 1)
    time.sleep(0.06)
    ui.key(KEY[key], 0)
    for m in reversed(mods):
        ui.key(MODS[m], 0)


def type_text(ui, text):
    for ch in text:
        if ch == "\n":
            chord(ui, "return")
            continue
        shift = ch.isupper() or ch in "_:"
        code = KEY[ch.lower()] if ch.isalpha() else KEY.get(ch)
        if code is None:
            raise SystemExit(f" unsupported char {ch!r}")
        if shift:
            ui.key(MODS["shift"], 1)
        ui.key(code, 1)
        ui.key(code, 0)
        if shift:
            ui.key(MODS["shift"], 0)
        time.sleep(0.02)


def main():
    cmd = sys.argv[1]
    ui = UInput()
    try:
        if cmd == "click":
            x, y = float(sys.argv[2]), float(sys.argv[3])
            btn = BTN_RIGHT if len(sys.argv) > 4 and sys.argv[4] == "right" else BTN_LEFT
            warp(x, y)
            click(ui, btn)
        elif cmd == "hover":
            warp(float(sys.argv[2]), float(sys.argv[3]))
            time.sleep(0.6)
        elif cmd == "holdclick":
            warp(float(sys.argv[2]), float(sys.argv[3]))
            ui.key(BTN_LEFT, 1)
            time.sleep(float(sys.argv[4]) if len(sys.argv) > 4 else 1.0)
            ui.key(BTN_LEFT, 0)
        elif cmd == "dragmodel":
            x1, y1, x2, y2 = map(float, sys.argv[2:6])
            warp(x1, y1)
            ui.key(BTN_LEFT, 1)
            time.sleep(0.25)
            dx, dy = x2 - x1, y2 - y1
            steps = 30
            for i in range(steps):
                ui._ev(EV_REL, REL_X, int(round((i + 1) * dx / steps)) - int(round(i * dx / steps)))
                ui._ev(EV_REL, REL_Y, int(round((i + 1) * dy / steps)) - int(round(i * dy / steps)))
                ui.sync()
                time.sleep(0.05)
            time.sleep(0.3)
            ui.key(BTN_LEFT, 0)
        elif cmd == "dclick":
            warp(float(sys.argv[2]), float(sys.argv[3]))
            click(ui)
            time.sleep(0.12)
            click(ui)
        elif cmd == "key":
            chord(ui, sys.argv[2])
        elif cmd == "type":
            type_text(ui, sys.argv[2])
        elif cmd == "drag":
            x1, y1, x2, y2 = map(float, sys.argv[2:6])
            resize = len(sys.argv) > 6 and sys.argv[6] == "resize"
            warp(x1, y1)
            ui.key(MODS["super"], 1)
            time.sleep(0.08)
            ui.key(BTN_RIGHT if resize else BTN_LEFT, 1)
            time.sleep(0.12)
            dx, dy = x2 - x1, y2 - y1
            steps = 24
            for i in range(steps):
                ui._ev(EV_REL, REL_X, int(round((i + 1) * dx / steps)) - int(round(i * dx / steps)))
                ui._ev(EV_REL, REL_Y, int(round((i + 1) * dy / steps)) - int(round(i * dy / steps)))
                ui.sync()
                time.sleep(0.03)
            time.sleep(0.1)
            ui.key(BTN_RIGHT if resize else BTN_LEFT, 0)
            ui.key(MODS["super"], 0)
        else:
            raise SystemExit(f"unknown cmd {cmd}")
    finally:
        ui.close()
    print("OK", cmd)


if __name__ == "__main__":
    main()
