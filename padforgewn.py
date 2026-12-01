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
