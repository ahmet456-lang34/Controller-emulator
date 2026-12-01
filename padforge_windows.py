#!/usr/bin/env python3
"""
PadForge Windows edition
Requirements: PyQt6, vgamepad, pynput
Also install the ViGEmBus driver (required by vgamepad).
"""
import copy
import json
import math
import sys
import threading
import time
from pathlib import Path

import vgamepad as vg
from pynput import keyboard, mouse
from PyQt6.QtCore import QPointF, QRectF, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QAbstractItemView,
)

PAD_NAME = "Xbox 360 Controller (PadForge)"
CONFIG_PATH = Path.home() / "AppData" / "Roaming" / "PadForge" / "config.json"
TICK = 0.008
WHEEL_PULSE = 0.06

# vgamepad uses XInput button names.
BUTTONS = {
    "A": vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
    "B": vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
    "X": vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
    "Y": vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
    "LB": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
    "RB": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
    "BACK": vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
    "START": vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
    "GUIDE": vg.XUSB_BUTTON.XUSB_GAMEPAD_GUIDE,
    "L3": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB,
    "R3": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
}
DPAD = {
    "DU": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
    "DD": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
    "DL": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
    "DR": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
}

ACTIONS = [
    ("Face Buttons", [("A", "A  (bottom)"), ("B", "B  (right)"), ("X", "X  (left)"), ("Y", "Y  (top)")]),
    ("Shoulders & Triggers", [("LB", "Left Bumper"), ("RB", "Right Bumper"), ("LT", "Left Trigger"), ("RT", "Right Trigger")]),
    ("Center", [("BACK", "Back / View"), ("START", "Start / Menu"), ("GUIDE", "Guide / Xbox")]),
    ("Stick Clicks", [("L3", "Left Stick Click"), ("R3", "Right Stick Click")]),
    ("D-Pad", [("DU", "D-Pad Up"), ("DD", "D-Pad Down"), ("DL", "D-Pad Left"), ("DR", "D-Pad Right")]),
    ("Left Stick", [("LSU", "Left Stick Up"), ("LSD", "Left Stick Down"), ("LSL", "Left Stick Left"),
                    ("LSR", "Left Stick Right"), ("WALK", "Walk modifier (half tilt)")]),
    ("Right Stick", [("RSU", "Right Stick Up"), ("RSD", "Right Stick Down"),
                     ("RSL", "Right Stick Left"), ("RSR", "Right Stick Right")]),
]
ALL_IDS = [aid for _, items in ACTIONS for aid, _ in items]

FPS_BINDINGS = {
    "A": ["KEY_SPACE", ""], "B": ["KEY_C", ""], "X": ["KEY_R", ""], "Y": ["KEY_Q", ""],
    "LB": ["KEY_G", ""], "RB": ["KEY_F", ""], "LT": ["BTN_RIGHT", ""], "RT": ["BTN_LEFT", ""],
    "BACK": ["KEY_TAB", ""], "START": ["KEY_ESC", ""], "GUIDE": ["KEY_F1", ""],
    "L3": ["KEY_LEFTSHIFT", ""], "R3": ["KEY_V", "BTN_MIDDLE"],
    "DU": ["KEY_UP", ""], "DD": ["KEY_DOWN", ""], "DL": ["KEY_LEFT", "WHEEL_DOWN"], "DR": ["KEY_RIGHT", "WHEEL_UP"],
    "LSU": ["KEY_W", ""], "LSD": ["KEY_S", ""], "LSL": ["KEY_A", ""], "LSR": ["KEY_D", ""],
    "WALK": ["KEY_LEFTCTRL", ""],
}
KEYBOARD_ONLY_BINDINGS = {
    "A": ["KEY_Z", ""], "B": ["KEY_X", ""], "X": ["KEY_C", ""], "Y": ["KEY_V", ""],
    "LB": ["KEY_A", ""], "RB": ["KEY_S", ""], "LT": ["KEY_Q", ""], "RT": ["KEY_W", ""],
    "BACK": ["KEY_BACKSPACE", ""], "START": ["KEY_ENTER", ""], "GUIDE": ["KEY_ESC", ""],
    "L3": ["KEY_LEFTSHIFT", ""], "R3": ["KEY_RIGHTSHIFT", ""],
    "DU": ["KEY_KP8", ""], "DD": ["KEY_KP2", ""], "DL": ["KEY_KP4", ""], "DR": ["KEY_KP6", ""],
    "LSU": ["KEY_UP", ""], "LSD": ["KEY_DOWN", ""], "LSL": ["KEY_LEFT", ""], "LSR": ["KEY_RIGHT", ""],
    "RSU": ["KEY_I", ""], "RSD": ["KEY_K", ""], "RSL": ["KEY_J", ""], "RSR": ["KEY_L", ""],
    "WALK": ["KEY_LEFTCTRL", ""],
}
MOUSE_NAMES = {
    "BTN_LEFT": "Mouse Left", "BTN_RIGHT": "Mouse Right", "BTN_MIDDLE": "Mouse Middle",
    "BTN_SIDE": "Mouse Side", "BTN_EXTRA": "Mouse Extra",
    "WHEEL_UP": "Wheel Up", "WHEEL_DOWN": "Wheel Down",
}

def mouse_defaults(mode="right"):
    return {"mode": mode, "sensitivity": 35, "curve": 1.2, "anti_deadzone": 8,
            "smoothing": 20, "invert_y": False}

def make_profile(bindings, mouse_cfg):
    full = {aid: ["", ""] for aid in ALL_IDS}
    full.update(copy.deepcopy(bindings))
    return {"bindings": full, "mouse": mouse_cfg}

def load_config():
    cfg = {}
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    cfg.setdefault("toggle_key", "KEY_SCROLLLOCK")
    cfg.setdefault("grab_keyboard", True)
    cfg.setdefault("grab_mouse", True)
    profiles = cfg.setdefault("profiles", {})
    if not profiles:
        profiles["FPS (Keyboard + Mouse)"] = make_profile(FPS_BINDINGS, mouse_defaults("right"))
        profiles["Keyboard Only"] = make_profile(KEYBOARD_ONLY_BINDINGS, mouse_defaults("off"))
    for prof in profiles.values():
        m = prof.setdefault("mouse", {})
        for key, val in mouse_defaults().items():
            m.setdefault(key, val)
        b = prof.setdefault("bindings", {})
        for aid in ALL_IDS:
            b.setdefault(aid, ["", ""])
    if cfg.get("active") not in profiles:
        cfg["active"] = next(iter(profiles))
    return cfg

def pretty(name):
    if not name:
        return "—"
    if name in MOUSE_NAMES:
        return MOUSE_NAMES[name]
    return name.replace("KEY_", "").replace("BTN_", "").replace("_", " ").title()

SPECIAL_KEYS = {
    keyboard.Key.space: "KEY_SPACE", keyboard.Key.tab: "KEY_TAB",
    keyboard.Key.enter: "KEY_ENTER", keyboard.Key.esc: "KEY_ESC",
    keyboard.Key.backspace: "KEY_BACKSPACE", keyboard.Key.delete: "KEY_DELETE",
    keyboard.Key.insert: "KEY_INSERT", keyboard.Key.home: "KEY_HOME",
    keyboard.Key.end: "KEY_END", keyboard.Key.page_up: "KEY_PAGEUP",
    keyboard.Key.page_down: "KEY_PAGEDOWN", keyboard.Key.up: "KEY_UP",
    keyboard.Key.down: "KEY_DOWN", keyboard.Key.left: "KEY_LEFT",
    keyboard.Key.right: "KEY_RIGHT", keyboard.Key.shift: "KEY_LEFTSHIFT",
    keyboard.Key.shift_l: "KEY_LEFTSHIFT", keyboard.Key.shift_r: "KEY_RIGHTSHIFT",
    keyboard.Key.ctrl: "KEY_LEFTCTRL", keyboard.Key.ctrl_l: "KEY_LEFTCTRL",
    keyboard.Key.ctrl_r: "KEY_RIGHTCTRL", keyboard.Key.alt: "KEY_LEFTALT",
    keyboard.Key.alt_l: "KEY_LEFTALT", keyboard.Key.alt_r: "KEY_RIGHTALT",
    keyboard.Key.caps_lock: "KEY_CAPSLOCK", keyboard.Key.scroll_lock: "KEY_SCROLLLOCK",
    keyboard.Key.f1: "KEY_F1", keyboard.Key.f2: "KEY_F2",
    keyboard.Key.f3: "KEY_F3", keyboard.Key.f4: "KEY_F4",
    keyboard.Key.f5: "KEY_F5", keyboard.Key.f6: "KEY_F6",
    keyboard.Key.f7: "KEY_F7", keyboard.Key.f8: "KEY_F8",
    keyboard.Key.f9: "KEY_F9", keyboard.Key.f10: "KEY_F10",
    keyboard.Key.f11: "KEY_F11", keyboard.Key.f12: "KEY_F12",
}
def key_name(key):
    if key in SPECIAL_KEYS:
        return SPECIAL_KEYS[key]
    ch = getattr(key, "char", None)
    if ch and ch.isprintable():
        if ch == " ":
            return "KEY_SPACE"
        return "KEY_" + ch.upper()
    return None

def clamp(v, lo=-1.0, hi=1.0):
    return max(lo, min(hi, v))

class Engine(QThread):
    state = pyqtSignal(dict)
    captured = pyqtSignal(str)
    status = pyqtSignal(str)
    fatal = pyqtSignal(str)
    toggled = pyqtSignal(bool)
    close_requested = pyqtSignal()

    def __init__(self, profile, toggle_key, grab_kb, grab_mouse):
        super().__init__()
        self.profile = profile
        self.toggle_key = toggle_key
        self.grab_kb = grab_kb
        self.grab_mouse = grab_mouse
        self.want_enabled = False
        self.enabled = False
        self.capture_pending = False
        self.running = True
        self.held = set()
        self.pulses = {}
        self.dx = self.dy = 0.0
        self.msx = self.msy = 0.0
        self.last_emit = 0.0
        self.lock = threading.RLock()
        self.pad = None
        self.k_listener = None
        self.m_listener = None
        self.last_mouse = None

    def run(self):
        try:
            self.pad = vg.VX360Gamepad()
            self.k_listener = keyboard.Listener(on_press=self.key_down, on_release=self.key_up)
            self.m_listener = mouse.Listener(on_move=self.mouse_move, on_click=self.mouse_click,
                                             on_scroll=self.mouse_scroll)
            self.k_listener.start()
            self.m_listener.start()
            self.status.emit("Windows input listeners ready. Virtual Xbox 360 controller created.")
        except Exception as exc:
            self.fatal.emit("Could not initialize the virtual controller/input listeners.\n"
                            "Install ViGEmBus and the Python requirements.\n\n" + str(exc))
            self.running = False
            return

        last_tick = time.monotonic()
        while self.running:
            now = time.monotonic()
            if self.want_enabled != self.enabled:
                self.enabled = self.want_enabled
                with self.lock:
                    self.held.clear()
                    self.pulses.clear()
                    self.dx = self.dy = self.msx = self.msy = 0.0
                if not self.enabled:
                    self.neutral()
                self.toggled.emit(self.enabled)
            if self.enabled:
                self.tick(now)
            time.sleep(TICK)
            last_tick = now
        self.neutral()
        for listener in (self.k_listener, self.m_listener):
            if listener:
                listener.stop()
        if self.pad:
            self.pad.reset()
            self.pad.update()

    def stop(self):
        self.running = False

    def key_down(self, key):
        name = key_name(key)
        if not name:
            return
        if name == "KEY_END":
            self.close_requested.emit()
            return
        if name == self.toggle_key:
            self.want_enabled = not self.want_enabled
            return
        with self.lock:
            if self.capture_pending:
                self.capture_pending = False
                self.captured.emit(name)
                return
            if self.enabled and self.grab_kb:
                self.held.add(name)

    def key_up(self, key):
        name = key_name(key)
        if name:
            with self.lock:
                self.held.discard(name)

    def mouse_move(self, x, y):
        with self.lock:
            if self.last_mouse is not None and self.enabled and self.grab_mouse:
                self.dx += x - self.last_mouse[0]
                self.dy += y - self.last_mouse[1]
            self.last_mouse = (x, y)

    def mouse_click(self, x, y, button, pressed):
        names = {mouse.Button.left: "BTN_LEFT", mouse.Button.right: "BTN_RIGHT",
                 mouse.Button.middle: "BTN_MIDDLE"}
        name = names.get(button)
        if not name:
            return
        with self.lock:
            if pressed and self.capture_pending:
                self.capture_pending = False
                self.captured.emit(name)
            elif self.enabled and self.grab_mouse:
                (self.held.add if pressed else self.held.discard)(name)

    def mouse_scroll(self, x, y, dx, dy):
        if not dy:
            return
        name = "WHEEL_UP" if dy > 0 else "WHEEL_DOWN"
        with self.lock:
            if self.capture_pending:
                self.capture_pending = False
                self.captured.emit(name)
            elif self.enabled and self.grab_mouse:
                self.held.add(name)
                self.pulses[name] = time.monotonic() + WHEEL_PULSE

    @staticmethod
    def keys_to_stick(act, prefix, scale):
        x = int(act.get(prefix + "R", False)) - int(act.get(prefix + "L", False))
        y = int(act.get(prefix + "D", False)) - int(act.get(prefix + "U", False))
        if x and y:
            x *= math.sqrt(0.5)
            y *= math.sqrt(0.5)
        return x * scale, y * scale

    @staticmethod
    def shape(v, m):
        mag = min(1.0, abs(v))
        if mag == 0:
            return 0.0
        mag = mag ** m["curve"]
        adz = m["anti_deadzone"] / 100.0
        mag = adz + (1.0 - adz) * mag
        return mag if v > 0 else -mag

    def mouse_vector(self, m):
        if m["mode"] == "off":
            self.dx = self.dy = self.msx = self.msy = 0.0
            return 0.0, 0.0
        gain = m["sensitivity"] / 400.0
        vx = self.dx * gain
        vy = self.dy * gain * (-1 if m["invert_y"] else 1)
        self.dx = self.dy = 0.0
        smooth = m["smoothing"] / 100.0
        self.msx = self.msx * smooth + self.shape(vx, m) * (1 - smooth)
        self.msy = self.msy * smooth + self.shape(vy, m) * (1 - smooth)
        if abs(self.msx) < 0.02: self.msx = 0.0
        if abs(self.msy) < 0.02: self.msy = 0.0
        return self.msx, self.msy

    def send_button(self, button, down):
        if down:
            self.pad.press_button(button=button)
        else:
            self.pad.release_button(button=button)

    def neutral(self):
        if not self.pad:
            return
        self.pad.reset()
        self.pad.update()
        self.state.emit({"on": {}, "ax": [0.0, 0.0, 0.0, 0.0]})

    def tick(self, now):
        with self.lock:
            for name, expiry in list(self.pulses.items()):
                if now >= expiry:
                    self.held.discard(name)
                    del self.pulses[name]
            held = set(self.held)
        prof = self.profile
        act = {a: any(s and s in held for s in srcs) for a, srcs in prof["bindings"].items()}
        for aid, button in BUTTONS.items():
            self.send_button(button, act.get(aid, False))
        for aid, button in DPAD.items():
            self.send_button(button, act.get(aid, False))
        self.pad.left_trigger(value=255 if act.get("LT") else 0)
        self.pad.right_trigger(value=255 if act.get("RT") else 0)

        lx, ly = self.keys_to_stick(act, "LS", 0.5 if act.get("WALK") else 1.0)
        rx, ry = self.keys_to_stick(act, "RS", 1.0)
        mx, my = self.mouse_vector(prof["mouse"])
        if prof["mouse"]["mode"] == "right":
            rx, ry = rx + mx, ry + my
        elif prof["mouse"]["mode"] == "left":
            lx, ly = lx + mx, ly + my
        axes = [clamp(v) for v in (lx, ly, rx, ry)]
        self.pad.left_joystick_float(x_value=axes[0], y_value=-axes[1])
        self.pad.right_joystick_float(x_value=axes[2], y_value=-axes[3])
        self.pad.update()
        if now - self.last_emit >= 0.033:
            self.last_emit = now
            self.state.emit({"on": act, "ax": axes})

class PadView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(440, 300)
        self.snap = {"on": {}, "ax": [0.0, 0.0, 0.0, 0.0]}
    def set_snap(self, snap):
        self.snap = snap
        self.update()
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = min(self.width() / 480, self.height() / 320)
        p.translate((self.width() - 480*s)/2, (self.height() - 320*s)/2)
        p.scale(s, s)
        on = self.snap["on"]
        lx, ly, rx, ry = self.snap["ax"]
        def lit(color, active):
            c = QColor(color); c.setAlpha(235 if active else 45); return c
        def label(rect, txt, active):
            p.setPen(QColor("#ffffff" if active else "#8a90a0"))
            p.setFont(QFont("Sans", 10, QFont.Weight.Bold))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, txt)
        def blob(cx, cy, r, color, active, txt=""):
            p.setPen(QPen(QColor(color), 2)); p.setBrush(lit(color, active))
            p.drawEllipse(QPointF(cx, cy), r, r)
            if txt: label(QRectF(cx-r, cy-r, 2*r, 2*r), txt, active)
        def slab(x, y, w, h, color, active, txt=""):
            p.setPen(QPen(QColor(color), 2)); p.setBrush(lit(color, active))
            p.drawRoundedRect(QRectF(x, y, w, h), 6, 6)
            if txt: label(QRectF(x, y, w, h), txt, active)
        p.setPen(QPen(QColor("#2a2e3b"), 2)); p.setBrush(QColor("#191c25"))
        p.drawRoundedRect(QRectF(20, 10, 440, 300), 60, 60)
        slab(60,22,110,16,"#9aa0b4",on.get("LT"),"LT"); slab(310,22,110,16,"#9aa0b4",on.get("RT"),"RT")
        slab(60,44,110,20,"#9aa0b4",on.get("LB"),"LB"); slab(310,44,110,20,"#9aa0b4",on.get("RB"),"RB")
        for cx,cy,ax,ay,click in ((120,135,lx,ly,"L3"),(290,225,rx,ry,"R3")):
            blob(cx,cy,44,"#5b6178",on.get(click))
            moved = math.hypot(ax,ay) > .05
            blob(cx+ax*22,cy+ay*22,22,"#7c5cff",moved or on.get(click))
        slab(178,197,24,24,"#9aa0b4",on.get("DU")); slab(178,229,24,24,"#9aa0b4",on.get("DD"))
        slab(146,213,28,24,"#9aa0b4",on.get("DL")); slab(206,213,28,28,"#9aa0b4",on.get("DR"))
        blob(360,169,15,"#3ddc84",on.get("A"),"A"); blob(394,135,15,"#ff5a5f",on.get("B"),"B")
        blob(326,135,15,"#4aa3ff",on.get("X"),"X"); blob(360,101,15,"#ffd23f",on.get("Y"),"Y")
        blob(212,115,8,"#9aa0b4",on.get("BACK")); blob(268,115,8,"#9aa0b4",on.get("START"))
        blob(240,85,13,"#3ddc84",on.get("GUIDE"))

QSS = """
QWidget { background: #14161c; color: #e6e8ee; font-size: 13px; }
QPushButton { background: #232734; border: 1px solid #323849; border-radius: 8px; padding: 7px 14px; }
QPushButton:hover { background: #2c3142; }
QPushButton:checked { background: #1f7a4d; border-color: #3ddc84; font-weight: bold; }
QComboBox { background: #232734; border: 1px solid #323849; border-radius: 8px; padding: 6px 10px; }
QTableWidget { background: #181b23; border: 1px solid #2a2e3b; border-radius: 8px; }
QHeaderView::section { background: #1b1e27; color: #9aa0b4; border: none; padding: 6px; }
QTableWidget::item:selected { background: #3a2f7a; }
QGroupBox { border: 1px solid #2a2e3b; border-radius: 10px; margin-top: 14px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; color: #7c5cff; font-weight: bold; }
QSlider::groove:horizontal { height: 6px; background: #2a2e3b; border-radius: 3px; }
QSlider::handle:horizontal { background: #7c5cff; width: 16px; margin: -5px 0; border-radius: 8px; }
"""

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PadForge — Windows Virtual Gamepad")
        self.resize(1140, 760)
        self.cfg = load_config()
        self.cap_target = None
        self.row_action = {}
        self.sliders = {}
        self.engine = Engine(self.profile(), self.cfg["toggle_key"],
                             self.cfg["grab_keyboard"], self.cfg["grab_mouse"])
        self.build_ui()
        self.engine.state.connect(self.pad.set_snap)
        self.engine.captured.connect(self.on_captured)
        self.engine.status.connect(self.statusBar().showMessage)
        self.engine.fatal.connect(lambda m: QMessageBox.critical(self, "PadForge", m))
        self.engine.toggled.connect(self.on_toggled)
        self.engine.close_requested.connect(self.close)
        self.refresh_profiles()
        self.load_profile_into_ui()
        self.engine.start()

    def profile(self):
        return self.cfg["profiles"][self.cfg["active"]]
    def save(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self.cfg, indent=2), encoding="utf-8")

    def build_ui(self):
        root = QWidget(); self.setCentralWidget(root); outer = QVBoxLayout(root)
        top = QHBoxLayout()
        title = QLabel("PADFORGE"); title.setStyleSheet("font-size:22px;font-weight:800;color:#7c5cff;")
        self.led = QLabel("○ standby")
        self.power = QPushButton("EMULATION OFF"); self.power.setCheckable(True); self.power.setMinimumWidth(170)
        self.power.clicked.connect(lambda on: setattr(self.engine, "want_enabled", on))
        self.toggle_btn = QPushButton(); self.toggle_btn.clicked.connect(self.rebind_toggle)
        self.update_toggle_label()
        top.addWidget(title); top.addWidget(self.led); top.addStretch(); top.addWidget(self.toggle_btn); top.addWidget(self.power)
        outer.addLayout(top)
        body = QHBoxLayout(); outer.addLayout(body, 1)
        left = QVBoxLayout(); prow = QHBoxLayout(); self.combo = QComboBox()
        self.combo.currentTextChanged.connect(self.switch_profile)
        for text, slot in (("New",self.new_profile),("Duplicate",self.dup_profile),("Delete",self.del_profile)):
            btn=QPushButton(text); btn.clicked.connect(slot); prow.addWidget(btn)
        prow.insertWidget(0,self.combo,1); left.addLayout(prow)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(["Gamepad input","Primary","Secondary"])
        self.table.verticalHeader().setVisible(False); self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setShowGrid(False); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.cellClicked.connect(self.on_cell); left.addWidget(self.table,1)
        brow=QHBoxLayout(); clear=QPushButton("Clear selected cell"); clear.clicked.connect(self.clear_cell)
        reset=QPushButton("Reset profile"); reset.clicked.connect(self.reset_profile)
        brow.addWidget(clear); brow.addWidget(reset); left.addLayout(brow); body.addLayout(left,5)
        right=QVBoxLayout(); self.pad=PadView(); right.addWidget(self.pad,3)
        box=QGroupBox("Mouse look"); form=QFormLayout(box); self.mode=QComboBox()
        for text,val in (("Right stick","right"),("Left stick","left"),("Off","off")): self.mode.addItem(text,val)
        self.mode.currentIndexChanged.connect(self.on_mode); form.addRow("Mouse drives",self.mode)
        for key,text,lo,hi,div in (("sensitivity","Sensitivity",1,100,1),("curve","Response curve",5,30,10),
                                   ("anti_deadzone","Anti-deadzone %",0,40,1),("smoothing","Smoothing %",0,90,1)):
            slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(lo,hi); val=QLabel(); val.setMinimumWidth(36)
            slider.valueChanged.connect(lambda v,k=key,d=div,lab=val:self.on_slider(k,v,d,lab))
            row=QWidget(); lay=QHBoxLayout(row); lay.setContentsMargins(0,0,0,0); lay.addWidget(slider,1); lay.addWidget(val)
            form.addRow(text,row); self.sliders[key]=(slider,val,div)
        self.invert=QCheckBox("Invert Y"); self.invert.toggled.connect(self.on_invert); form.addRow("",self.invert)
        self.grab_kb=QCheckBox("Read keyboard while active"); self.grab_kb.setChecked(self.cfg["grab_keyboard"])
        self.grab_kb.toggled.connect(lambda v:self.on_grab("grab_keyboard","grab_kb",v))
        self.grab_ms=QCheckBox("Read mouse while active"); self.grab_ms.setChecked(self.cfg["grab_mouse"])
        self.grab_ms.toggled.connect(lambda v:self.on_grab("grab_mouse","grab_mouse",v))
        form.addRow("",self.grab_kb); form.addRow("",self.grab_ms); right.addWidget(box,2); body.addLayout(right,4)

    def refresh_profiles(self):
        self.combo.blockSignals(True); self.combo.clear(); self.combo.addItems(list(self.cfg["profiles"]))
        self.combo.setCurrentText(self.cfg["active"]); self.combo.blockSignals(False)
    def load_profile_into_ui(self):
        m=self.profile()["mouse"]; self.engine.profile=self.profile()
        self.mode.blockSignals(True); self.mode.setCurrentIndex(max(0,self.mode.findData(m["mode"]))); self.mode.blockSignals(False)
        for key,(slider,val,div) in self.sliders.items():
            slider.blockSignals(True); slider.setValue(round(m[key]*div)); slider.blockSignals(False)
            val.setText(f"{m[key]:.1f}" if div>1 else str(m[key]))
        self.invert.blockSignals(True); self.invert.setChecked(m["invert_y"]); self.invert.blockSignals(False)
        self.refresh_table()
    def refresh_table(self):
        b=self.profile()["bindings"]; t=self.table; t.clearSpans(); t.clearContents()
        t.setRowCount(sum(len(items)+1 for _,items in ACTIONS)); self.row_action={}; r=0
        for group,items in ACTIONS:
            hdr=QTableWidgetItem(group.upper()); hdr.setFlags(Qt.ItemFlag.NoItemFlags)
            hdr.setForeground(QColor("#7c5cff")); hdr.setBackground(QColor("#1b1e27"))
            t.setItem(r,0,hdr); t.setSpan(r,0,1,3); r+=1
            for aid,text in items:
                self.row_action[r]=aid; name=QTableWidgetItem(text); name.setFlags(Qt.ItemFlag.ItemIsEnabled); t.setItem(r,0,name)
                for col in (1,2):
                    cell=QTableWidgetItem(pretty(b[aid][col-1])); cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    cell.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable); t.setItem(r,col,cell)
                r+=1
    def mark_capture_cell(self):
        aid,idx=self.cap_target
        for row,a in self.row_action.items():
            if a==aid:
                cell=self.table.item(row,idx+1); cell.setText("▶ press a key, button or wheel"); cell.setBackground(QColor("#3a2f7a"))
    def on_cell(self,row,col):
        if row not in self.row_action or col not in (1,2): return
        target=(self.row_action[row],col-1); self.cap_target=target; self.engine.capture_pending=True
        self.refresh_table(); self.mark_capture_cell(); QTimer.singleShot(8000,lambda:self.cancel_capture(target))
    def cancel_capture(self,target):
        if self.cap_target==target:
            self.cap_target=None; self.engine.capture_pending=False; self.refresh_table()
            self.statusBar().showMessage("Capture timed out")
    def rebind_toggle(self):
        self.cap_target=("toggle",0); self.engine.capture_pending=True
        self.toggle_btn.setText("▶ press the new toggle key")
        QTimer.singleShot(8000,lambda:self.cancel_capture(("toggle",0)) or self.update_toggle_label())
    def update_toggle_label(self):
        self.toggle_btn.setText(f"Toggle key: {pretty(self.cfg['toggle_key'])}")
    def on_captured(self,name):
        target=self.cap_target; self.cap_target=None
        if target is None:return
        if target[0]=="toggle":
            self.cfg["toggle_key"]=name; self.engine.toggle_key=name
            for prof in self.cfg["profiles"].values():
                for srcs in prof["bindings"].values(): srcs[:]=["" if s==name else s for s in srcs]
            self.update_toggle_label(); self.statusBar().showMessage(f"Toggle key set to {pretty(name)}")
        else:
            if name==self.cfg["toggle_key"]:
                self.statusBar().showMessage("That key is already the toggle key."); self.refresh_table(); return
            aid,idx=target; b=self.profile()["bindings"]; moved=None
            for other,srcs in b.items():
                for i,s in enumerate(srcs):
                    if s==name and (other,i)!=(aid,idx): srcs[i]=""; moved=other
            b[aid][idx]=name
            self.statusBar().showMessage(f"Bound {pretty(name)} to {aid}"+(f" (moved from {moved})" if moved else ""))
        self.save(); self.refresh_table()
    def clear_cell(self):
        row,col=self.table.currentRow(),self.table.currentColumn()
        if row in self.row_action and col in (1,2):
            self.profile()["bindings"][self.row_action[row]][col-1]=""; self.save(); self.refresh_table()
    def reset_profile(self):
        self.cfg["profiles"][self.cfg["active"]]=make_profile(FPS_BINDINGS,mouse_defaults("right"))
        self.save(); self.load_profile_into_ui()
    def switch_profile(self,name):
        if name in self.cfg["profiles"]:
            self.cfg["active"]=name; self.save(); self.load_profile_into_ui()
    def new_profile(self):
        name,ok=QInputDialog.getText(self,"New profile","Profile name:")
        if ok and name and name not in self.cfg["profiles"]:
            self.cfg["profiles"][name]=make_profile(FPS_BINDINGS,mouse_defaults("right")); self.cfg["active"]=name
            self.save(); self.refresh_profiles(); self.load_profile_into_ui()
    def dup_profile(self):
        name,ok=QInputDialog.getText(self,"Duplicate profile","New profile name:")
        if ok and name and name not in self.cfg["profiles"]:
            self.cfg["profiles"][name]=copy.deepcopy(self.profile()); self.cfg["active"]=name
            self.save(); self.refresh_profiles(); self.load_profile_into_ui()
    def del_profile(self):
        if len(self.cfg["profiles"])<2:return
        del self.cfg["profiles"][self.cfg["active"]]; self.cfg["active"]=next(iter(self.cfg["profiles"]))
        self.save(); self.refresh_profiles(); self.load_profile_into_ui()
    def on_mode(self,_):
        self.profile()["mouse"]["mode"]=self.mode.currentData(); self.save()
    def on_slider(self,key,value,div,label):
        real=value/div if div>1 else value; self.profile()["mouse"][key]=real
        label.setText(f"{real:.1f}" if div>1 else str(real)); self.save()
    def on_invert(self,on):
        self.profile()["mouse"]["invert_y"]=on; self.save()
    def on_grab(self,cfg_key,attr,value):
        self.cfg[cfg_key]=value; setattr(self.engine,attr,value); self.save()
    def on_toggled(self,on):
        self.power.blockSignals(True); self.power.setChecked(on)
        self.power.setText("EMULATION ON" if on else "EMULATION OFF"); self.power.blockSignals(False)
        self.led.setText("● ACTIVE: inputs are routed to the virtual pad" if on else "○ standby")
        self.led.setStyleSheet("color:#3ddc84;" if on else "color:#8a90a0;")
    def closeEvent(self,event):
        self.engine.stop(); self.engine.wait(2500); super().closeEvent(event)

def main():
    app=QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(QSS)
    win=MainWindow(); win.show(); sys.exit(app.exec())

if __name__=="__main__":
    main()
