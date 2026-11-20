#!/usr/bin/env python3
"""Record mouse and keyboard input on Hyprland and write a replay script.

    .venv/bin/python assets/recorder.py -o assets/usage.py

Reads all input devices with evdev, which needs read access to
/dev/input/event* (e.g. membership in the input group), and asks Hyprland for
the cursor position. Key codes are translated with the keyboard layout of
Hyprland via libxkbcommon, so Shift, AltGr and non-US layouts give the right
characters.

What gets recorded:
- clicks and drags, including the modifiers held (Shift, Ctrl, Alt, Super),
  also modifier changes during a drag
- pointer moves between the actions
Moves and drags become straight lines from start to end, taking MOVE_TIME. Drags keep their recorded way after the shortcut of a
freehand tool (pen, brush, highlighter; the keys are read from the Satty
config) and with --keep-paths. With Shift held these tools draw straight
lines, so only the ends of such segments are kept, taking MOVE_TIME each.
- wheel scrolling, with modifiers
- typed text, with Backspace removing typos from the recorded text
- other keys and key combinations like Ctrl+Z
- with --waits the pauses between the actions; without, the actions follow
  each other directly and wait() can be added by hand where needed

Recording stops with the stop key (default Escape, not recorded) or Ctrl+C in
the terminal. The generated script uses replay.py, see there for its options.
"""

import argparse
import ctypes
import ctypes.util
import json
import os
import re
import select
import sys
import time
import tomllib
from datetime import datetime

import evdev
from evdev import ecodes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay  # noqa: E402

MODIFIER_KEYS = {
    ecodes.KEY_LEFTSHIFT: "shift",
    ecodes.KEY_RIGHTSHIFT: "shift",
    ecodes.KEY_LEFTCTRL: "ctrl",
    ecodes.KEY_RIGHTCTRL: "ctrl",
    ecodes.KEY_LEFTALT: "alt",
    ecodes.KEY_RIGHTALT: "alt",  # unless it is AltGr in the layout
    ecodes.KEY_LEFTMETA: "super",
    ecodes.KEY_RIGHTMETA: "super",
}
# keys only changing the xkb state: AltGr (if not Alt), Caps Lock, Num Lock
LOCK_KEYS = {ecodes.KEY_RIGHTALT, ecodes.KEY_CAPSLOCK, ecodes.KEY_NUMLOCK}
BUTTON_NAMES = {ecodes.BTN_LEFT: "left", ecodes.BTN_RIGHT: "right", ecodes.BTN_MIDDLE: "middle"}
MIN_WAIT = 0.05  # shorter pauses between actions are dropped
CLICK_DISTANCE = 4  # pointer movement in pixels up to which a press is a click
SAMPLE_TIME = 0.016  # interval of reading the pointer position
MOVE_TIME = 0.2  # duration of moves and straight drags
# tool names of Satty (TOOL_NAMES in src/tools/mod.rs) and their default keys;
# with the freehand tools drags keep their recorded way
TOOLS = {
    "pointer", "crop", "pen", "highlighter", "brush", "line", "arrow", "rectangle",
    "ellipse", "text", "marker", "fringe-pixelate", "pixelate", "fringe", "blur",
    "blackout", "highlight", "spotlight", "lensblur", "image",
}
DEFAULT_TOOL_KEYS = {
    "v": "pointer", "c": "crop", "p": "pen", "h": "highlighter", "b": "brush",
    "i": "line", "z": "arrow", "r": "rectangle", "e": "ellipse", "t": "text",
    "m": "marker", "x": "fringe-pixelate", "u": "blur", "X": "blackout",
    "g": "highlight", "s": "spotlight", "U": "lensblur", "o": "image",
}
FREEHAND_TOOLS = {"pen", "brush", "highlighter"}
DOUBLE_CLICK_TIME = 0.4  # GTK default for two clicks to be a double click
DOUBLE_CLICK_DISTANCE = 8
SCROLL_GAP = 0.4  # wheel events closer than this are merged into one scroll()

# touchpad gestures, with the timings of libinput
TAP_TIME = 0.18  # longer touches are no taps
TAP_MOVE_MM = 1.3  # touches moving more are no taps
DRAG_GAP = 0.3  # a touch this soon after a tap starts tap-and-drag
SCROLL_MM = 4.0  # two-finger movement per recorded wheel click
FINGER_TOOLS = {
    ecodes.BTN_TOOL_FINGER: 1,
    ecodes.BTN_TOOL_DOUBLETAP: 2,
    ecodes.BTN_TOOL_TRIPLETAP: 3,
    ecodes.BTN_TOOL_QUADTAP: 4,
    ecodes.BTN_TOOL_QUINTTAP: 5,
}
TAP_BUTTONS = {1: ecodes.BTN_LEFT, 2: ecodes.BTN_RIGHT, 3: ecodes.BTN_MIDDLE}


# --- keyboard layout --------------------------------------------------------


class Xkb:
    """Translate evdev key codes with libxkbcommon."""

    def __init__(self, layout, variant="", model="", options="", rules=""):
        lib = ctypes.CDLL(ctypes.util.find_library("xkbcommon") or "libxkbcommon.so.0")
        vp, u32 = ctypes.c_void_p, ctypes.c_uint32

        class RuleNames(ctypes.Structure):
            _fields_ = [(n, ctypes.c_char_p) for n in ("rules", "model", "layout", "variant", "options")]

        lib.xkb_context_new.restype = vp
        lib.xkb_context_new.argtypes = [ctypes.c_int]
        lib.xkb_keymap_new_from_names.restype = vp
        lib.xkb_keymap_new_from_names.argtypes = [vp, ctypes.POINTER(RuleNames), ctypes.c_int]
        lib.xkb_state_new.restype = vp
        lib.xkb_state_new.argtypes = [vp]
        lib.xkb_state_update_key.argtypes = [vp, u32, ctypes.c_int]
        lib.xkb_state_key_get_utf8.argtypes = [vp, u32, ctypes.c_char_p, ctypes.c_size_t]
        lib.xkb_state_key_get_one_sym.restype = u32
        lib.xkb_state_key_get_one_sym.argtypes = [vp, u32]
        lib.xkb_keymap_key_get_syms_by_level.argtypes = [vp, u32, u32, u32, ctypes.POINTER(ctypes.POINTER(u32))]
        lib.xkb_keysym_get_name.argtypes = [u32, ctypes.c_char_p, ctypes.c_size_t]

        def enc(s):
            return s.encode() if s else None

        names = RuleNames(enc(rules), enc(model), enc(layout), enc(variant), enc(options))
        self.lib = lib
        self.ctx = lib.xkb_context_new(0)
        self.keymap = lib.xkb_keymap_new_from_names(self.ctx, ctypes.byref(names), 0)
        if not self.keymap:
            raise RuntimeError(f"cannot create keymap for layout {layout!r} variant {variant!r}")
        self.state = lib.xkb_state_new(self.keymap)

    def update(self, code, down):
        self.lib.xkb_state_update_key(self.state, code + 8, 1 if down else 0)

    def text(self, code):
        """Character(s) the key produces with the current modifiers."""
        buf = ctypes.create_string_buffer(64)
        self.lib.xkb_state_key_get_utf8(self.state, code + 8, buf, len(buf))
        return buf.value.decode(errors="replace")

    def _name(self, sym):
        buf = ctypes.create_string_buffer(64)
        self.lib.xkb_keysym_get_name(sym, buf, len(buf))
        return buf.value.decode()

    def keysym(self, code):
        """Keysym name with the current modifiers, e.g. Return, ISO_Left_Tab."""
        return self._name(self.lib.xkb_state_key_get_one_sym(self.state, code + 8))

    def base_keysym(self, code):
        """Keysym name without modifiers, e.g. z for Ctrl+Z."""
        syms = ctypes.POINTER(ctypes.c_uint32)()
        n = self.lib.xkb_keymap_key_get_syms_by_level(self.keymap, code + 8, 0, 0, ctypes.byref(syms))
        return self._name(syms[0]) if n > 0 else None


def hypr_keyboard():
    """Layout settings of the main keyboard in Hyprland."""
    keyboards = json.loads(replay.hypr("j/devices")).get("keyboards", [])
    kb = next((k for k in keyboards if k.get("main")), keyboards[0] if keyboards else {})
    return {k: kb.get(k, "") for k in ("layout", "variant", "model", "options", "rules")}


# --- recording --------------------------------------------------------------


class Recorder:
    def __init__(self, xkb, tolerance, keep_paths=False, tool_keys=None, waits=False):
        self.xkb = xkb
        self.tolerance = tolerance
        self.keep_paths = keep_paths
        self.waits = waits
        self.tool_keys = DEFAULT_TOOL_KEYS if tool_keys is None else tool_keys
        self.freehand = False  # the current tool draws freehand
        self.steps = []
        self.last_end = None  # end time of the last action, for wait()
        self.mods = {}  # held modifier key code -> name
        self.mod_used = set()  # modifier key codes used for something while held
        self.text = None  # pending typed text: [start, end, chars]
        self.wheel = None  # pending scroll: [start, end, clicks, x, y, mods]
        self.press = None  # pending button press: dict
        self.hover = []  # pointer positions (t, x, y) since the last action
        self.last_pos = None  # where the last pointer action ended
        self.last_click = None  # (end, x, y, step) of the last click

    # helpers

    def held(self):
        return sorted(set(self.mods.values()), key=["ctrl", "alt", "shift", "super"].index)

    def add(self, code, start, end=None, pos=None, end_pos=None):
        """Add an action; pointer actions give where they start and end."""
        if pos:
            self.add_move(start, pos)
        self.add_wait(start)
        self.steps.append(code)
        self.last_end = start if end is None else end
        if end_pos:
            self.last_pos = end_pos
        # keep the movement after the action, e.g. after a tap emitted late
        self.hover = [p for p in self.hover if p[0] > self.last_end]

    def add_wait(self, start):
        if self.waits and self.last_end is not None and start - self.last_end >= MIN_WAIT:
            self.steps.append(f"wait({start - self.last_end:.2f})")

    def add_move(self, until, pos):
        """Move straight in MOVE_TIME from where the last pointer action ended to pos."""
        if not self.last_pos or max(abs(a - b) for a, b in zip(pos, self.last_pos)) <= CLICK_DISTANCE:
            return
        # the pointer arrives when the recorded movement ended
        moving = [p for p in self.hover if p[0] <= until]
        t1 = moving[-1][0] if len(moving) >= 2 else until
        t0 = t1 - MOVE_TIME
        if self.last_end is not None and t0 < self.last_end:
            t0, t1 = self.last_end, self.last_end + MOVE_TIME
        self.add_wait(t0)
        (x0, y0), (x1, y1) = self.last_pos, pos
        self.steps.append(f"move([(0.00, {x0}, {y0}), ({MOVE_TIME:.2f}, {x1}, {y1})])")
        self.last_end = t1

    def flush(self):
        if self.text:
            start, end, chars = self.text
            self.text = None
            if chars in self.tool_keys:  # a single tool key, not typed text
                self.freehand = self.tool_keys[chars] in FREEHAND_TOOLS
                if chars != chars.lower():
                    # wtype types "X" as its own key without Shift, which
                    # doesn't match the binding <Shift>x; press Shift+x instead
                    self.add(f"key({chars.lower()!r}, mods=['shift'])", start, end)
                    chars = ""
            if chars:
                self.add(f"type_text({chars!r})", start, end)
        if self.wheel:
            start, end, clicks, x, y, mods = self.wheel
            self.wheel = None
            if clicks:
                self.add(f"scroll({clicks}, {x}, {y}{fmt_mods(mods)})", start, end, (x, y), (x, y))

    # events

    def key(self, code, value, t):
        """value: 1 press, 0 release, 2 auto repeat."""
        is_mod = code in MODIFIER_KEYS and not (
            code == ecodes.KEY_RIGHTALT and self.xkb.base_keysym(code) == "ISO_Level3_Shift"
        )
        if value != 2:
            self.xkb.update(code, value == 1)

        if is_mod:
            if value == 1:
                self.mods[code] = MODIFIER_KEYS[code]
                self.mod_used.discard(code)
                if self.press:
                    self.mod_used.add(code)
                self.mod_event(f"+{MODIFIER_KEYS[code]}", t)
            elif value == 0:
                name = self.mods.pop(code, None)
                if name:
                    self.mod_event(f"-{name}", t)
                    if code not in self.mod_used and not self.press:
                        self.flush()
                        self.add(f'# key({self.xkb.base_keysym(code)!r})  # modifier pressed alone', t)
            return
        if value == 0 or code in LOCK_KEYS:
            return

        self.mod_used.update(self.mods)
        held = self.held()
        combo = [m for m in held if m != "shift"]
        if combo:
            self.flush()
            keys = ", ".join(repr(k) for k in [*held, self.xkb.base_keysym(code)])
            prefix = "# " if "super" in combo else ""
            note = "  # compositor shortcut" if prefix else ""
            self.add(f"{prefix}hotkey({keys}){note}", t)
            return

        text = self.xkb.text(code)
        if text and text.isprintable():
            if self.wheel:
                self.flush()
            if not self.text:
                self.text = [t, t, ""]
            self.text[1] = t
            self.text[2] += text
            return
        if code == ecodes.KEY_BACKSPACE and self.text and self.text[2]:
            self.text[1] = t
            self.text[2] = self.text[2][:-1]
            return
        self.flush()
        if "shift" in held:  # e.g. Shift+Tab: the base key with Shift held
            self.add(f"key({self.xkb.base_keysym(code)!r}, mods=['shift'])", t)
        else:
            self.add(f"key({self.xkb.keysym(code)!r})", t)

    def mod_event(self, change, t):
        if self.press:
            self.press["path"].append((t, change))

    def button(self, code, value, t, pos):
        if value == 1 and not self.press:
            self.flush()
            self.mod_used.update(self.mods)
            self.press = {"code": code, "t": t, "mods": self.held(), "path": [(t, *pos)]}
        elif value == 0 and self.press and self.press["code"] == code:
            self.motion(t, pos)
            self.finish_press(t)

    def motion(self, t, pos):
        if self.press:
            path = self.press["path"]
            last = next(p for p in reversed(path) if len(p) == 3)
            if pos != last[1:]:
                path.append((t, *pos))
        elif not self.hover or pos != self.hover[-1][1:]:
            self.hover.append((t, *pos))

    def finish_press(self, t):
        p = self.press
        self.press = None
        button = BUTTON_NAMES.get(p["code"], p["code"])
        btn = "" if button == "left" else f", button={button!r}"
        x0, y0 = p["path"][0][1:]
        points = [q for q in p["path"] if len(q) == 3]
        moved = max(max(abs(x - x0), abs(y - y0)) for _, x, y in points)
        if moved <= CLICK_DISTANCE and not any(len(q) == 2 for q in p["path"]):
            dur = t - p["t"]
            hold = f", duration={dur:.2f}" if dur > 0.3 else ""
            code = f"click({x0}, {y0}{btn}{fmt_mods(p['mods'])}{hold})"
            last = self.last_click
            if (last and self.steps and self.steps[-1] is last[3] and not hold
                    and p["t"] - last[0] <= DOUBLE_CLICK_TIME
                    and max(abs(x0 - last[1]), abs(y0 - last[2])) <= DOUBLE_CLICK_DISTANCE):
                # replay keeps single clicks apart, a double click is explicit
                self.steps[-1] = f"double_click({last[1]}, {last[2]}{btn}{fmt_mods(p['mods'])})"
                self.last_end = t
                self.last_click = None
                return
            self.add(code, p["t"], t, (x0, y0), (x0, y0))
            self.last_click = (t, x0, y0, self.steps[-1])
            return
        x1, y1 = points[-1][1:]
        if self.keep_paths or self.freehand:
            points = shift_lines(p["path"], "shift" in p["mods"])
            path, end = fmt_path(points, p["t"], self.tolerance), points[-1][0]
        else:
            # a straight line from press to release in MOVE_TIME;
            # modifier changes come before the end point
            end = p["t"] + MOVE_TIME
            changes = [q for q in p["path"] if len(q) == 2]
            path = fmt_path([(p["t"], x0, y0), *changes, (end, x1, y1)], p["t"], 0)
        self.add(
            f"drag({path}{btn}{fmt_mods(p['mods'])})",
            p["t"],
            end,
            (x0, y0),
            (x1, y1),
        )

    def wheel_event(self, clicks, t, pos):
        mods = self.held()
        self.mod_used.update(self.mods)
        w = self.wheel
        if w and t - w[1] < SCROLL_GAP and (w[3], w[4]) == pos and w[5] == mods:
            w[1] = t
            w[2] += clicks
            return
        self.flush()
        self.wheel = [t, t, clicks, *pos, mods]


def fmt_mods(mods):
    return f", mods={mods!r}" if mods else ""


def shift_lines(path, shift):
    """Keep only the ends of the straight lines drawn with Shift held.

    Freehand tools draw a straight line from where Shift was pressed to where
    it is released; releasing and pressing it again starts the next line.
    Each line takes MOVE_TIME, the freehand parts keep their timing.
    """
    out = []
    t_new = path[0][0]
    t_prev = path[0][0]
    pending = None  # the last point of the current Shift line

    def put(point, line):
        nonlocal t_new, t_prev
        t_new += MOVE_TIME if line else point[0] - t_prev
        t_prev = point[0]
        out.append((t_new, *point[1:]))

    for i, q in enumerate(path):
        if len(q) == 2:  # modifier change
            if q[1] in ("+shift", "-shift"):
                if pending:
                    put(pending, True)
                    pending = None
                shift = q[1] == "+shift"
            out.append((t_new, q[1]))
        elif i == 0 or not shift:
            put(q, False)
        else:
            pending = q
            t_prev = q[0]
    if pending:
        put(pending, True)
    return out


def simplify(points, tolerance):
    """Ramer-Douglas-Peucker on (t, x, y) points, keeping the timing of kept points."""
    if len(points) < 3 or tolerance <= 0:
        return points
    (_, x1, y1), (_, x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    length = (dx * dx + dy * dy) ** 0.5
    best, index = -1.0, 0
    for i, (_, x, y) in enumerate(points[1:-1], 1):
        if length:
            d = abs(dy * (x - x1) - dx * (y - y1)) / length
        else:
            d = ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
        if d > best:
            best, index = d, i
    if best <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[: index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def fmt_path(path, t0, tolerance):
    """Format the path, simplifying the point runs between modifier changes."""
    out, run = [], []
    for p in path:
        if len(p) == 3:
            run.append(p)
            continue
        out += simplify(run, tolerance)
        run = run[-1:]  # the segment after the change starts at the last point
        out.append(p)
    out += simplify(run, tolerance)
    items, seen = [], None
    for p in out:
        if len(p) == 2:
            items.append(repr(p[1]))
        elif p is not seen:
            items.append(f"({p[0] - t0:.2f}, {p[1]}, {p[2]})")
            seen = p
    return "[" + ", ".join(items) + "]"


def satty_tool_keys(path):
    """Characters selecting a tool: the defaults with the [keybinds] of the config."""
    keys = dict(DEFAULT_TOOL_KEYS)
    try:
        with open(path, "rb") as f:
            binds = tomllib.load(f).get("keybinds", {})
    except FileNotFoundError:
        return keys
    for binding, command in binds.items():
        # only single characters, optionally with Shift, can be detected as text
        m = re.fullmatch(r"((?:<Shift>)?)(\S)", binding)
        if not m:
            continue
        char = m.group(2).upper() if m.group(1) else m.group(2)
        if command in TOOLS:
            keys[char] = command
        else:  # "none" or another command
            keys.pop(char, None)
    return keys


# --- touchpad ---------------------------------------------------------------


def is_touchpad(caps):
    keys = caps.get(ecodes.EV_KEY, [])
    absolute = [a[0] if isinstance(a, tuple) else a for a in caps.get(ecodes.EV_ABS, [])]
    return ecodes.BTN_TOOL_FINGER in keys and ecodes.ABS_MT_POSITION_X in absolute


class Touchpad:
    """Turn touches into clicks, tap-and-drag and two-finger scrolling.

    The kernel reports only touches; libinput turns them into clicks for
    Hyprland. This follows the libinput defaults: a short touch without
    movement is a tap, 1/2/3 fingers give left/right/middle, a touch right
    after a one-finger tap holds the button until the finger lifts.
    """

    def __init__(self, dev, rec, natural):
        self.rec = rec
        self.natural = natural
        info = dict(dev.capabilities(absinfo=True).get(ecodes.EV_ABS, []))

        def units_per_mm(code):
            a = info.get(code)
            if a is None:
                return 1.0
            return a.resolution or max(1.0, (a.max - a.min) / 100)

        self.res = (units_per_mm(ecodes.ABS_X), units_per_mm(ecodes.ABS_Y))
        self.fingers = 0
        self.touch = None  # the touch in progress
        self.tap = None  # (down, up, pos) of a one-finger tap, waiting for a drag

    def click(self, button, down, up, pos):
        self.rec.button(button, 1, down, pos)
        self.rec.button(button, 0, up, pos)

    def flush(self):
        """Emit a waiting tap now, e.g. before a key press."""
        if self.tap:
            down, up, pos = self.tap
            self.tap = None
            self.click(ecodes.BTN_LEFT, down, up, pos)

    def tick(self, now):
        tc = self.touch
        if self.tap and not tc and now - self.tap[1] > DRAG_GAP:
            self.flush()
        if tc and tc["after_tap"] and not tc["dragging"] and now - tc["t"] > TAP_TIME:
            self.start_drag(tc)

    def start_drag(self, tc):
        tc["dragging"] = True
        down, _, pos = tc["after_tap"]
        self.rec.button(ecodes.BTN_LEFT, 1, down, pos)

    def event(self, ev, t):
        if ev.type == ecodes.EV_KEY:
            if ev.code in FINGER_TOOLS:
                n = FINGER_TOOLS[ev.code]
                if not ev.value:
                    if self.fingers == n:
                        self.fingers = 0
                else:
                    self.fingers = n
                    if self.touch:
                        self.touch["fingers"] = max(self.touch["fingers"], self.fingers)
            elif ev.code == ecodes.BTN_TOUCH:
                self.touch_down(t) if ev.value else self.touch_up(t)
            elif ev.code in BUTTON_NAMES and ev.value in (0, 1):  # pressed down
                if self.touch:
                    self.touch["clicked"] = True
                self.flush()
                self.rec.button(ev.code, ev.value, t, replay.cursor_pos())
        elif ev.type == ecodes.EV_ABS and self.touch and ev.code in (ecodes.ABS_X, ecodes.ABS_Y):
            self.move(ev.code == ecodes.ABS_Y, ev.value, t)

    def touch_down(self, t):
        after = None
        if self.tap and t - self.tap[1] <= DRAG_GAP:
            after, self.tap = self.tap, None
        else:
            self.flush()
        self.touch = {
            "t": t, "pos": replay.cursor_pos(), "start": [None, None], "last": [None, None],
            "fingers": max(1, self.fingers), "moved": False, "clicked": False,
            "scroll": 0.0, "scrolled": False, "after_tap": after, "dragging": False,
        }

    def move(self, axis, value, t):
        tc = self.touch
        if tc["start"][axis] is None:
            tc["start"][axis] = tc["last"][axis] = value
            return
        delta = (value - tc["last"][axis]) / self.res[axis]
        tc["last"][axis] = value
        if not tc["moved"] and None not in tc["start"]:
            dx = (tc["last"][0] - tc["start"][0]) / self.res[0]
            dy = (tc["last"][1] - tc["start"][1]) / self.res[1]
            tc["moved"] = (dx * dx + dy * dy) ** 0.5 > TAP_MOVE_MM
            if tc["moved"] and tc["after_tap"] and tc["fingers"] == 1:
                self.start_drag(tc)
        if axis and tc["moved"] and tc["fingers"] == 2:
            tc["scroll"] += delta
            while abs(tc["scroll"]) >= SCROLL_MM:
                down = tc["scroll"] > 0
                tc["scroll"] -= SCROLL_MM if down else -SCROLL_MM
                tc["scrolled"] = True
                self.rec.wheel_event(1 if down == self.natural else -1, t, replay.cursor_pos())

    def touch_up(self, t):
        tc, self.touch = self.touch, None
        if not tc:
            return
        if tc["dragging"]:
            self.rec.button(ecodes.BTN_LEFT, 0, t, replay.cursor_pos())
            return
        after = tc["after_tap"]
        if after:  # the touch after a tap was no drag: the tap was a click
            self.click(ecodes.BTN_LEFT, *after)
        if tc["clicked"] or tc["scrolled"] or tc["moved"] or t - tc["t"] > TAP_TIME:
            return
        if tc["fingers"] == 1:
            self.tap = (tc["t"], t, tc["pos"])
        elif tc["fingers"] in TAP_BUTTONS:
            self.click(TAP_BUTTONS[tc["fingers"]], tc["t"], t, tc["pos"])


def natural_scroll():
    try:
        return bool(json.loads(replay.hypr("j/getoption input:touchpad:natural_scroll")).get("int"))
    except (ValueError, OSError):
        return False


# --- main -------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--output", help="write the script to this file instead of stdout")
    ap.add_argument("--stop-key", default="KEY_ESC", help="evdev name of the key that stops (default KEY_ESC)")
    ap.add_argument("--layout", help="XKB layout, e.g. de; default: from Hyprland")
    ap.add_argument("--variant", help="XKB variant, e.g. nodeadkeys")
    ap.add_argument("--waits", action="store_true",
                    help="keep the pauses between the actions as wait()")
    ap.add_argument("--keep-paths", action="store_true",
                    help="keep the recorded way of drags, e.g. for freehand drawing")
    config = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                          "satty", "config.toml")
    ap.add_argument("--config", default=config,
                    help=f"Satty config with the tool keys (default {config})")
    ap.add_argument("--tolerance", type=float, default=1.0,
                    help="with --keep-paths: pixels a path may be simplified by, 0 keeps all")
    args = ap.parse_args()

    stop_code = ecodes.ecodes.get(args.stop_key)
    if stop_code is None:
        ap.error(f"unknown key {args.stop_key}")

    kb = hypr_keyboard()
    if args.layout:
        kb.update(layout=args.layout, variant=args.variant or "")
    xkb = Xkb(**kb)
    tool_keys = satty_tool_keys(args.config)
    freehand = sorted(k for k, v in tool_keys.items() if v in FREEHAND_TOOLS)
    print(f"freehand tool keys: {' '.join(freehand) or 'none'}", file=sys.stderr)
    rec = Recorder(xkb, args.tolerance, args.keep_paths, tool_keys, args.waits)

    devices, touchpads = [], {}
    natural = natural_scroll()
    for path in evdev.list_devices():
        dev = evdev.InputDevice(path)
        caps = dev.capabilities()
        if ecodes.EV_KEY in caps:
            devices.append(dev)
            if is_touchpad(caps):
                touchpads[dev.fd] = Touchpad(dev, rec, natural)
                print(f"touchpad: {dev.name}", file=sys.stderr)
    if not devices:
        sys.exit("no input devices readable: is the user in the input group?")

    window = replay.satty_window()
    print(f"layout {kb['layout'] or 'us'} {kb['variant']}".rstrip(), file=sys.stderr)
    print(f"Satty window at {window}" if window else "no Satty window found", file=sys.stderr)
    print(f"Recording ... stop with {args.stop_key} or Ctrl+C here.", file=sys.stderr)

    interrupted = False
    try:
        running = True
        while running:
            busy = rec.press or any(tp.tap or tp.touch for tp in touchpads.values())
            ready, _, _ = select.select(devices, [], [], 0.01 if busy else SAMPLE_TIME)
            for dev in ready:
                touchpad = touchpads.get(dev.fd)
                for ev in dev.read():
                    t = ev.timestamp()
                    if touchpad:
                        touchpad.event(ev, t)
                    elif ev.type == ecodes.EV_KEY:
                        if ev.code == stop_code:
                            if ev.value == 1:
                                running = False
                            continue
                        if ev.code in BUTTON_NAMES or ecodes.BTN_MOUSE <= ev.code < ecodes.BTN_JOYSTICK:
                            if ev.value in (0, 1):
                                rec.button(ev.code, ev.value, t, replay.cursor_pos())
                        elif ev.code < ecodes.BTN_MISC:
                            if ev.code not in MODIFIER_KEYS:
                                for tp in touchpads.values():
                                    tp.flush()  # a waiting tap came before this key
                            rec.key(ev.code, ev.value, t)
                    elif ev.type == ecodes.EV_REL and ev.code == ecodes.REL_WHEEL:
                        rec.wheel_event(ev.value, t, replay.cursor_pos())
            now = time.time()
            for tp in touchpads.values():
                tp.tick(now)
            rec.motion(now, replay.cursor_pos())
    except KeyboardInterrupt:
        interrupted = True
    for tp in touchpads.values():
        tp.flush()
    rec.flush()
    steps = rec.steps
    if interrupted and steps and steps[-1].startswith("hotkey('ctrl', 'c')"):
        steps.pop()
    while steps and steps[-1].startswith("wait("):
        steps.pop()

    lines = [
        "#!/usr/bin/env python3",
        f'"""Demo recorded with assets/recorder.py on {datetime.now():%Y-%m-%d %H:%M}.',
        "",
        "Replay: .venv/bin/python assets/usage.py [--offset DX DY] [--speed F] [--max-pause S] [--delay S]",
        "Edit freely: remove mistakes, adjust waits, coordinates or texts; see replay.py.",
        '"""',
        "",
        "import os",
        "import sys",
        "",
        "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))",
        "from replay import *  # noqa: E402,F403",
        "",
    ]
    if window:
        lines += [f"origin({window[0]}, {window[1]})  # Satty window when recording", ""]
    lines += steps
    script = "\n".join(lines) + "\n"
    if args.output:
        with open(args.output, "w") as f:
            f.write(script)
        print(f"{len(steps)} steps written to {args.output}", file=sys.stderr)
    else:
        print(script)


if __name__ == "__main__":
    main()
