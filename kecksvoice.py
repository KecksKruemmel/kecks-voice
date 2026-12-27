import collections
import ctypes
import json
import math
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.request

import keyboard
import numpy as np
import pyperclip
import sounddevice as sd
from faster_whisper import WhisperModel
from PIL import Image, ImageChops, ImageDraw, ImageTk

import sprache
import stoff
import themen
from sprache import tr

try:
    import pystray
    HAVE_TRAY = True
except ImportError:
    HAVE_TRAY = False

try:
    import winreg
except ImportError:
    winreg = None

APP_NAME = "KecksVoice"
VERSION = "2.3"
FROZEN = getattr(sys, "frozen", False)
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "kecksvoice.json")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SAMPLE_RATE = 16000
MIN_SECONDS = 0.4

DEFAULTS = {
    "hotkey": "right shift",
    "model": "small",
    "language": "auto",
    "ollama": False,
    "ollama_model": "llama3.2",
    "autostart": False,
    "theme": "dunkel",
    "ui_language": "auto",
}
MODELS = [("tiny", "Tiny"), ("base", "Base"), ("small", "Small"), ("medium", "Medium"), ("large-v3", "Large")]
THEMES = [(key, values[0]) for key, values in themen.THEMES.items()] + [("glass", "Glas"), ("amethyst", "Amethyst")]
GLASS_THEMES = {"glass", "amethyst"}
LANGS = [("auto", "Auto"), ("de", "Deutsch"), ("en", "Englisch")]
KEY_NAMES = {
    "right shift": "Shift rechts",
    "right ctrl": "Strg rechts",
    "right alt": "Alt Gr",
    "alt gr": "Alt Gr",
    "caps lock": "Feststelltaste",
    "scroll lock": "Rollen",
    "pause": "Pause",
}
BLOCKED_KEYS = {"space", "enter", "backspace", "tab", "delete", "esc", "shift", "ctrl", "alt",
                "left windows", "right windows", "windows"}
SHARED_CODES = {"right ctrl": 29, "right alt": 56}

GLASS_BG = "#000000"
BG = "#171310"
WELL = BG
SURFACE = "#211b17"
RAISED = "#2c241f"
HOVER = "#342b25"
LINE = "#2b231e"
EDGE = "#40352d"
LIP = "#0e0b09"
TEXT = "#efe6dc"
MUTED = "#9a8b7e"
ACCENT = "#d39256"
ON_ACCENT = "#1b140f"
GOOD = "#6fbf8a"
BAD = "#e2614f"
OV_BG = "#1d1814"
OV_LINE = "#3a3029"
OV_TEXT = TEXT
OV_MUTED = MUTED
OV_ACCENT = ACCENT
OV_GOOD = GOOD
LIST_BG, LIST_TEXT, LIST_MUTED = BG, TEXT, MUTED
KEY = "#010101"

PALETTE_NAMES = ("SURFACE", "RAISED", "HOVER", "LINE", "EDGE", "LIP", "TEXT", "MUTED",
                 "ACCENT", "ON_ACCENT", "GOOD", "BAD", "OV_BG", "OV_LINE")
KEKS_PALETTE = {name: globals()[name] for name in PALETTE_NAMES}
AMETHYST_PALETTE = {
    "SURFACE": "#161a33", "RAISED": "#1f2446", "HOVER": "#282e58", "LINE": "#1e2342",
    "EDGE": "#363c6e", "LIP": "#0a0c1a", "TEXT": "#e4d8ff", "MUTED": "#8c82b4",
    "ACCENT": "#7f8cff", "ON_ACCENT": "#0b0f24", "GOOD": "#8cc8ff", "BAD": "#ff6b8b",
    "OV_BG": "#121530", "OV_LINE": "#2e3466",
}

FONT, SEMI = "Segoe UI", "Segoe UI Semibold"
SS = 4
RADIUS = 6
WIN_W, PAD = 420, 24
IW = WIN_W - 2 * PAD

FILLERS = {
    "de": r"\b(?:äh+m?|ähm+|öh+m?|öhm+|hm+|mhm+)\b",
    "en": r"\b(?:u+h+m*|u+m+|e+r+m*|hmm+|mhm+)\b",
}

try:
    import winsound

    def beep(freq, ms=60):
        threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()
except ImportError:
    def beep(freq, ms=60):
        pass


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


def autostart_command():
    if FROZEN:
        return f'"{sys.executable}" --tray'
    py = sys.executable
    pyw = py[:-10] + "pythonw.exe" if py.lower().endswith("python.exe") else py
    return f'"{pyw}" "{os.path.abspath(__file__)}" --tray'


def set_autostart(enabled):
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def key_label(name):
    return tr(KEY_NAMES[name]) if name in KEY_NAMES else (name.upper() if len(name) <= 3 else name.title())


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def rgba(h, a):
    return rgb(h) + (max(0, min(255, int(a))),)


def down(img, w, h):
    return img.resize((int(w), int(h)), Image.Resampling.BOX)


def cookie_image(size=64, bite=True):
    S = size * SS
    u = S / 100
    img = Image.new("RGBA", (S, S), rgba("#e0a35a", 0))
    d = ImageDraw.Draw(img)
    d.ellipse([3 * u, 3 * u, 97 * u, 97 * u], fill="#b26c2c")
    d.ellipse([6 * u, 5 * u, 94 * u, 92 * u], fill="#e0a35a")
    d.ellipse([15 * u, 11 * u, 68 * u, 50 * u], fill="#eab66f")
    for x, y, r in [(31, 30, 7), (57, 25, 6), (24, 57, 6.5), (49, 50, 7.5), (72, 62, 6), (41, 76, 6), (76, 42, 5)]:
        d.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r * 0.85) * u], fill="#4a2a16")
        d.ellipse([(x - r * 0.5) * u, (y - r * 0.55) * u, (x - r * 0.05) * u, (y - r * 0.15) * u], fill="#6e4426")
    if bite:
        mask = Image.new("L", (S, S), 255)
        md = ImageDraw.Draw(mask)
        for cx, cy, r in ((88, 13, 14), (98, 29, 12), (75, 3, 11)):
            md.ellipse([(cx - r) * u, (cy - r) * u, (cx + r) * u, (cy + r) * u], fill=0)
        img.putalpha(ImageChops.multiply(img.getchannel("A"), mask))
    return down(img, size, size)


def check_mark(size, color):
    S = size * SS
    img = Image.new("RGBA", (S, S), rgba(color, 0))
    ImageDraw.Draw(img).line([(0.15 * S, 0.55 * S), (0.4 * S, 0.8 * S), (0.85 * S, 0.25 * S)],
                             fill=rgba(color, 255), width=int(S * 0.14), joint="curve")
    return down(img, size, size)


def blend(a, b, p):
    return tuple(int(x + (y - x) * p) for x, y in zip(rgb(a), rgb(b)))


def pick_fonts():
    have = set(tkfont.families())
    if {"Segoe UI Variable Text", "Segoe UI Variable Text Semibold"} <= have:
        return "Segoe UI Variable Text", "Segoe UI Variable Text Semibold"
    return "Segoe UI", "Segoe UI Semibold"


def plain_palette(theme):
    if theme in GLASS_THEMES:
        return {**(AMETHYST_PALETTE if theme == "amethyst" else KEKS_PALETTE), "BG": GLASS_BG, "WELL": GLASS_BG}
    look = stoff.look(theme)
    plate, key, text, dark = look["plate"], look["key"], look["text"], look["dark"]
    return {
        "BG": plate, "WELL": plate, "SURFACE": key, "RAISED": stoff.mix(key, text, 0.06 if dark else 0.0), "HOVER": stoff.mix(key, text, 0.12),
        "LINE": stoff.mix(plate, "#000000", 0.35 if dark else 0.12), "EDGE": stoff.mix(plate, text, 0.1), "LIP": look["well"],
        "TEXT": text, "MUTED": look["muted"], "ACCENT": look["accent"], "ON_ACCENT": stoff.ink(look["accent"]), "GOOD": "#6fcf87" if dark else "#1f7a3a",
        "BAD": "#ff6b57" if dark else "#b3261a", "OV_BG": key, "OV_LINE": stoff.edge(key),
    }


def known_theme(cfg):
    theme = cfg.get("theme")
    return theme if theme in dict(THEMES) else "dunkel"


def set_palette(cfg):
    global OV_TEXT, OV_MUTED, OV_ACCENT, OV_GOOD, LIST_BG, LIST_TEXT, LIST_MUTED
    globals().update(plain_palette(known_theme(cfg)))
    LIST_BG = SURFACE if BG == GLASS_BG else stoff.deep(BG, SURFACE)
    LIST_TEXT, LIST_MUTED = TEXT, MUTED
    OV_TEXT, OV_MUTED, OV_ACCENT, OV_GOOD = TEXT, MUTED, ACCENT, GOOD


class MARGINS(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


def style_window(root, glass):
    def colorref(h):
        r, g, b = rgb(h)
        return r | g << 8 | b << 16
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        dwm = ctypes.windll.dwmapi

        def put(attr, val):
            v = ctypes.c_uint(val)
            return dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0
        put(20, 1 if sum(rgb(BG)) < 384 else 0)
        m = -1 if glass else 0
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(MARGINS(m, m, m, m)))
        backdrop = put(38, 3 if glass else 1)
        put(34, 0xFFFFFFFF if glass else colorref(LINE))
        put(35, 0xFFFFFFFF if glass else colorref(WELL))
        put(36, colorref(TEXT))
        return backdrop
    except Exception:
        return False


def clean_rules(text, lang):
    if lang in FILLERS:
        text = re.sub(FILLERS[lang], "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+,", ",", text)
    text = re.sub(r",(\s*,)+", ",", text)
    text = re.sub(r"\s{2,}", " ", text).strip(" ,")
    if text:
        text = text[0].upper() + text[1:]
    return text


def clean_llm(text, model):
    prompt = (
        "Bereinige dieses diktierte Transkript. Entferne Fuellwoerter und "
        "Selbstkorrekturen (behalte nur die endgueltige Aussage), korrigiere "
        "Gross und Kleinschreibung und Satzzeichen. Aendere sonst nichts, "
        "uebersetze nichts, fuege nichts hinzu. Gib NUR den bereinigten Text aus.\n\n"
        f"Transkript: {text}"
    )
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(
        "http://localhost:11434/api/generate", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())["response"].strip() or text
    except Exception:
        return text


def paste(text):
    try:
        old = pyperclip.paste()
        restorable = old or not ctypes.windll.user32.CountClipboardFormats()
    except Exception:
        restorable = False
    if not restorable:
        keyboard.write(" ".join(text.split()))
        return
    pyperclip.copy(text)
    time.sleep(0.05)
    keyboard.send("ctrl+v")
    time.sleep(0.5)
    try:
        if pyperclip.paste() == text:
            pyperclip.copy(old)
    except Exception:
        pass


def key_filter(name):
    names, code = {name}, SHARED_CODES.get(name)
    if code:
        buffer = ctypes.create_unicode_buffer(64)
        if ctypes.windll.user32.GetKeyNameTextW(code << 16 | 1 << 24, buffer, 64):
            names.add(keyboard.normalize_name(buffer.value))
    return code or name, lambda e: e.scan_code not in SHARED_CODES.values() or e.name in names


def claim_instance(show):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.restype = ctypes.c_void_p
    kernel.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    kernel.SetEvent.argtypes = kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    signal = kernel.CreateEventW(None, False, False, APP_NAME + ".show")
    if ctypes.get_last_error() not in (5, 183):
        return lambda: bool(signal) and kernel.WaitForSingleObject(signal, 0) == 0
    if signal:
        if show:
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
            kernel.SetEvent(signal)
        kernel.CloseHandle(signal)
    return None


class Engine:
    def __init__(self, cfg, events):
        self.cfg = cfg
        self.events = events
        self.model = None
        self.frames = []
        self.recording = False
        self.level = 0.0
        self.lock = threading.Lock()
        self.jobs = queue.Queue()
        self.stream = None
        self.heard = 0.0
        self.mic_retry = 0.0
        self.mic_error = None

    def load_model(self):
        name = self.cfg["model"]
        self.events.put(("loading", name))
        try:
            model = WhisperModel(name, device="cpu", compute_type="int8")
        except Exception as e:
            if name == self.cfg["model"]:
                self.events.put(("error", tr("Das Modell konnte nicht geladen werden: {}").format(e)))
            return
        if name == self.cfg["model"]:
            self.model = model
            self.events.put(("ready", None))

    def start_audio(self):
        self.open_mic()
        threading.Thread(target=self._worker, daemon=True).start()

    def open_mic(self):
        if self.stream is not None and time.monotonic() - self.heard < 1.0:
            return True
        if time.monotonic() < self.mic_retry:
            return False
        try:
            if self.stream is not None:
                self.stream.close()
                self.stream = None
            sd._terminate()
            sd._initialize()
            stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=self._cb
            )
            stream.start()
            self.stream, self.heard, self.mic_error = stream, time.monotonic(), None
            self.events.put(("mic", sd.query_devices(kind="input")["name"]))
            return True
        except Exception as e:
            self.level = 0.0
            self.mic_retry = time.monotonic() + 2.0
            self.mic_error = tr("Kein Mikrofon verfügbar: {}").format(e)
            self.events.put(("error", self.mic_error))
            return False

    def _cb(self, indata, frames, t, status):
        self.heard = time.monotonic()
        rms = float(np.sqrt(np.mean(indata ** 2)))
        self.level = min(1.0, rms * 14)
        if self.recording:
            self.frames.append(indata.copy())

    def start(self):
        if self.model is None or self.recording or not self.open_mic():
            return
        with self.lock:
            if self.recording:
                return
            self.frames = []
            self.recording = True
        beep(900)
        self.events.put(("state", "rec"))

    def stop(self):
        with self.lock:
            if not self.recording:
                return
            self.recording = False
            frames, self.frames = self.frames, []
        beep(600)
        if not frames:
            self.events.put(("state", "idle"))
            return
        audio = np.concatenate(frames, axis=0).flatten()
        if len(audio) / SAMPLE_RATE < MIN_SECONDS:
            self.events.put(("state", "idle"))
            return
        self.events.put(("state", "proc"))
        self.jobs.put(audio)

    def _worker(self):
        while True:
            audio = self.jobs.get()
            try:
                lang = None if self.cfg["language"] == "auto" else self.cfg["language"]
                segments, info = self.model.transcribe(audio, language=lang, vad_filter=True, beam_size=5)
                raw = " ".join(s.text.strip() for s in segments).strip()
                if not raw:
                    self.events.put(("state", "idle"))
                    continue
                text = clean_rules(raw, info.language)
                if self.cfg["ollama"]:
                    text = clean_llm(text, self.cfg["ollama_model"])
                if text:
                    self.events.put(("done", text))
                    paste(text)
                else:
                    self.events.put(("state", "idle"))
            except Exception as e:
                self.events.put(("error", tr("Fehler bei der Erkennung: {}").format(e)))


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


class Overlay:
    W, H = 300, 48
    BARS = 36

    def __init__(self, root):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        self.win.configure(bg=KEY)
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(f"{self.W}x{self.H}+{(sw - self.W) // 2}+{sh - self.H - 90}")
        self.c = tk.Canvas(self.win, width=self.W, height=self.H, bg=KEY, highlightthickness=0)
        self.c.pack()
        self.win.withdraw()
        self.visible = False
        self.bars = collections.deque([0.0] * self.BARS, maxlen=self.BARS)
        self.photo = None
        self.restyle()

    def restyle(self):
        self.check = check_mark(14, OV_GOOD)
        self.case = Image.new("RGBA", (self.W, self.H), rgba(KEY, 255))
        self.case.alpha_composite(stoff.key(self.W, self.H, OV_BG, 0, radius=10))

    def show(self):
        if not self.visible:
            self.bars.extend([0.0] * self.BARS)
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.visible = True

    def hide(self):
        if self.visible:
            self.win.withdraw()
            self.visible = False

    def draw(self, state, level, t, text="", seconds=0):
        W, H = self.W, self.H
        cy = H / 2
        img = Image.new("RGBA", (W * SS, H * SS), rgba(OV_ACCENT, 0))
        d = ImageDraw.Draw(img)
        if state == "rec":
            self.bars.append(level)
            x = 20
            for v in self.bars:
                h = 3 + min(1.0, v * 1.3) * 24
                d.rounded_rectangle([x * SS, (cy - h / 2) * SS, (x + 3) * SS, (cy + h / 2) * SS],
                                    radius=SS * 1.5, fill=rgb(OV_ACCENT))
                x += 6
        elif state == "proc":
            for i in range(3):
                a = 0.35 + 0.65 * max(0.0, math.sin(t * 6 - i * 0.8))
                x, r = 252 + i * 12, 3
                color = tuple(int(c * a + b * (1 - a)) for c, b in zip(rgb(OV_ACCENT), rgb(OV_BG)))
                d.ellipse([(x - r) * SS, (cy - r) * SS, (x + r) * SS, (cy + r) * SS], fill=color)
        frame = self.case.copy()
        frame.alpha_composite(down(img, W, H))
        if state == "done":
            frame.alpha_composite(self.check, (20, int(cy - 7)))
        self.photo = ImageTk.PhotoImage(frame)

        c = self.c
        c.delete("all")
        c.create_image(0, 0, image=self.photo, anchor="nw")
        if state == "rec":
            c.create_text(W - 20, cy, text=clock(seconds), fill=OV_TEXT, anchor="e", font=(FONT, 10))
        elif state == "proc":
            c.create_text(24, cy, text=tr("Wird verarbeitet"), fill=OV_TEXT, anchor="w", font=(FONT, 10))
        elif state == "done":
            preview = text if len(text) <= 32 else text[:31] + "…"
            c.create_text(42, cy, text=preview, fill=OV_TEXT, anchor="w", font=(FONT, 10))


class Segmented(tk.Canvas):
    def __init__(self, master, options, value, command, width, columns=None):
        self.columns = columns or len(options)
        rows = math.ceil(len(options) / self.columns)
        self.step = 40 if rows == 1 else 34
        super().__init__(master, width=width, height=self.step * rows, bg=master.cget("bg"), highlightthickness=0, cursor="hand2")
        self.options, self.value, self.command, self.w = [(key, tr(label)) for key, label in options], value, command, width
        self.hover = None
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", lambda e: self._set_hover(self._idx(e.x, e.y)))
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self._draw()

    def _idx(self, x, y):
        i = max(0, min(self.columns - 1, int(x / (self.w / self.columns)))) + max(0, y // self.step) * self.columns
        return i if i < len(self.options) else None

    def _set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self._draw()

    def _click(self, e):
        i = self._idx(e.x, e.y)
        if i is not None and self.options[i][0] != self.value:
            self.value = self.options[i][0]
            self._draw()
            self.command(self.value)

    def _draw(self):
        gap = 5
        sw = (self.w - gap) // self.columns
        height = int(self["height"])
        img = Image.new("RGBA", (self.w, height), rgba(BG, 255))
        img.alpha_composite(stoff.well(self.w - 10, height - 10, LIST_BG))
        spots = []
        for i, (v, _) in enumerate(self.options):
            on, x, y = v == self.value, gap + i % self.columns * sw, i // self.columns * self.step
            if on:
                img.alpha_composite(stoff.key(sw - gap - 2, self.step - 14, RAISED, 0, down=True, radius=5), (x + 2, y + 7))
            spots.append((x + (sw - gap) / 2, y + self.step / 2))
        self.photo = ImageTk.PhotoImage(img)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        for i, ((x, y), (v, label)) in enumerate(zip(spots, self.options)):
            size = 9
            while size > 6 and tkfont.Font(family=FONT, size=size).measure(label) > sw - gap - 8:
                size -= 1
            fill = ACCENT if v == self.value else TEXT if i == self.hover else MUTED
            self.create_text(x, y, text=label, fill=fill, font=(FONT, size))


class ThemeChips(Segmented):
    def _draw(self):
        gap = 5
        sw = (self.w - gap) // self.columns
        img = Image.new("RGBA", (self.w, int(self["height"])), rgba(BG, 255))
        labels = []
        for i, (v, label) in enumerate(self.options):
            on, x, y = v == self.value, gap + i % self.columns * sw, i // self.columns * self.step
            own = plain_palette(v)
            face = own["SURFACE"]
            if i == self.hover and not on:
                face = stoff.mix(face, own["TEXT"], 0.08)
            img.alpha_composite(stoff.chip(sw - gap, self.step - 10, face, own["ACCENT"], on), (x - 5, y))
            labels.append((x + 8, y + self.step / 2, label, own["TEXT"], on))
        self.photo = ImageTk.PhotoImage(img)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        for x, y, label, color, on in labels:
            size = 9
            while size > 6 and tkfont.Font(family=FONT, size=size).measure(label) > sw - gap - (50 if on else 30):
                size -= 1
            self.create_text(x, y, text=label, fill=color, anchor="w", font=(FONT, size))


class Toggle(tk.Canvas):
    def __init__(self, master, value, command):
        self.W, self.H = 54, 32
        super().__init__(master, width=self.W, height=self.H, bg=master.cget("bg"), highlightthickness=0, cursor="hand2")
        self.value, self.command = value, command
        self.pos = 1.0 if value else 0.0
        self.bind("<Button-1>", self._click)
        self._draw()

    def set(self, value):
        self.value = value
        self._animate()

    def _click(self, _):
        self.value = not self.value
        self._animate()
        self.command(self.value)

    def _animate(self):
        target = 1.0 if self.value else 0.0
        self.pos += (target - self.pos) * 0.5
        if abs(target - self.pos) < 0.05:
            self.pos = target
        self._draw()
        if self.pos != target:
            self.after(16, self._animate)

    def _draw(self):
        self.photo = ImageTk.PhotoImage(stoff.switch(self.W - 8, self.H - 8, round(self.pos, 2), (BG, ACCENT)))
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")


class KeyCap(tk.Canvas):
    H = 40

    def __init__(self, master, text, command, width=160):
        self.w = width
        super().__init__(master, height=self.H + 3, bg=master.cget("bg"), highlightthickness=0, cursor="hand2")
        self.hover = self.active = False
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.set(text)

    def _hover(self, v):
        self.hover = v
        self._draw()

    def set(self, text, active=False):
        self.text, self.active = text, active
        self._draw()

    def _draw(self):
        w, h = self.w, self.H
        self.configure(width=w)
        img = Image.new("RGBA", (w, h + 3), rgba(BG, 255))
        img.alpha_composite(stoff.key(w - 10, h - 7, HOVER if self.hover else RAISED, down=self.active), (0, 0))
        self.photo = ImageTk.PhotoImage(img)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        self.create_text(w / 2, h / 2 + 1, text=self.text, fill=ACCENT if self.active else TEXT, font=(FONT, 10))


class Meter(tk.Canvas):

    def __init__(self, master, width, height=34):
        super().__init__(master, width=width, height=height, bg=LIST_BG, highlightthickness=0)
        self.rest = stoff.mix(LIST_BG, LIST_TEXT, 0.3)
        self.middle, self.reach = height / 2, height / 2 - 1
        self.items = [self.create_rectangle(x, self.middle - 1, x + 2, self.middle + 1, fill=self.rest, outline="") for x in range(0, width - 2, 5)]
        self.levels = collections.deque([1] * len(self.items), maxlen=len(self.items))
        self.color = self.rest
        self.still = 0

    def update_level(self, level, color):
        size = max(1, round(min(1.0, level * 1.4) * self.reach))
        self.still = self.still + 1 if size == 1 else 0
        if color != self.color:
            self.color = color
            for item in self.items:
                self.itemconfigure(item, fill=color)
        if self.still > len(self.items):
            return
        self.levels.append(size)
        for i, (item, h) in enumerate(zip(self.items, self.levels)):
            self.coords(item, i * 5, self.middle - h, i * 5 + 2, self.middle + h)


class LinkButton(tk.Label):
    def __init__(self, master, text, command):
        super().__init__(master, text=tr(text), bg=master.cget("bg"), fg=MUTED, font=(FONT, 9), cursor="hand2")
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.configure(fg=TEXT))
        self.bind("<Leave>", lambda e: self.configure(fg=MUTED))


STATUS = {
    "loading": "Modell wird geladen",
    "idle": "Bereit",
    "rec": "Aufnahme",
    "proc": "Wird verarbeitet",
    "done": "Eingefügt",
    "error": "Fehler",
}


class App:
    def __init__(self, window_wanted=lambda: False):
        self.window_wanted = window_wanted
        self.cfg = load_config()
        self.events = queue.Queue()
        self.engine = Engine(self.cfg, self.events)
        self.state = "loading"
        self.done_until = 0.0
        self.hook_handles = []
        self.capturing = False
        self.hist_rows = []
        self.rec_since = 0.0
        self.page = "main"
        self.hint_reset = None
        self.last_text = ""
        self.state_msg = None
        self.history = []
        self.mic_name = "Mikrofon wird gesucht"
        self.body = None

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.resizable(False, False)
        self.icon_photo = ImageTk.PhotoImage(cookie_image(64))
        self.root.iconphoto(True, self.icon_photo)
        self.rebuild()
        self._fit_window()
        self.overlay = Overlay(self.root)

        threading.Thread(target=self._boot, daemon=True).start()
        self.bind_hotkey()
        self.tick()
        self.start_tray()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if "--tray" in sys.argv and getattr(self, "tray", None):
            self.root.withdraw()

    def _boot(self):
        self.engine.start_audio()
        self.engine.load_model()

    def _rule(self, parent, top=18, bottom=16):
        tk.Frame(parent, bg=EDGE, height=1).pack(fill="x", pady=(top, bottom))

    def _row(self, parent, title, sub=None, pady=(0, 14)):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=pady)
        txt = tk.Frame(row, bg=BG)
        txt.pack(side="left")
        tk.Label(txt, text=tr(title), bg=BG, fg=TEXT, font=(FONT, 10)).pack(anchor="w")
        if sub:
            tk.Label(txt, text=tr(sub), bg=BG, fg=MUTED, font=(FONT, 9), wraplength=IW - 70, justify="left").pack(anchor="w")
        return row

    def rebuild(self):
        global FONT, SEMI
        sprache.set(self.cfg["ui_language"])
        set_palette(self.cfg)
        FONT, SEMI = pick_fonts()
        glass = known_theme(self.cfg) in GLASS_THEMES
        if self.body is not None:
            self.body.destroy()
        self.root.configure(bg=WELL)
        self.hist_rows = []
        self._build()
        if self.page == "main":
            for text, stamp in reversed(self.history):
                self.add_history(text, stamp)
        self.set_state(self.state, self.state_msg)
        self.root.update_idletasks()
        self.root.geometry(f"{WIN_W}x{self.root.winfo_reqheight()}")
        if getattr(self, "overlay", None):
            self.overlay.restyle()
        if not style_window(self.root, glass) and glass:
            self.cfg["theme"] = "dunkel"
            save_config(self.cfg)
            self.rebuild()
            self.flash_hint(tr("Der Glas-Effekt braucht Windows 11."))

    def _build(self):
        body = self.body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=PAD, pady=(16, 14))

        (self._settings_page if self.page == "settings" else self._main_page)(body)

    def go(self, page):
        if self.capturing:
            return
        self.page = page
        self.rebuild()

    def _main_page(self, body):
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, 14))
        tk.Label(head, text="Kecks", bg=BG, fg=TEXT, bd=0, padx=0, font=(SEMI, 13)).pack(side="left")
        tk.Label(head, text="Voice", bg=BG, fg=ACCENT, bd=0, padx=0, font=(SEMI, 13)).pack(side="left")
        LinkButton(head, "Einstellungen", lambda: self.go("settings")).pack(side="right")

        shell = tk.Canvas(body, width=IW, height=168, bg=BG, highlightthickness=0)
        shell.pack(fill="x")
        self.shell_photo = ImageTk.PhotoImage(stoff.well(IW - 10, 156, LIST_BG))
        shell.create_image(0, 0, image=self.shell_photo, anchor="nw")
        inner = IW - 42
        self.status = shell.create_text(21, 32, anchor="w", fill=LIST_TEXT, font=(SEMI, 15))
        self.time = shell.create_text(IW - 21, 32, anchor="e", fill=LIST_TEXT, font=(FONT, 15))
        self.screen = shell
        self.meter = Meter(shell, inner)
        shell.create_window(21, 58, window=self.meter, anchor="nw")
        self.hint = tk.Label(shell, bg=LIST_BG, fg=LIST_MUTED, bd=0, padx=0, font=(FONT, 9), wraplength=inner, justify="left", anchor="nw")
        shell.create_window(21, 104, window=self.hint, anchor="nw", width=inner, height=50)

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(18, 0))
        tk.Label(head, text=tr("Letzte Diktate"), bg=BG, fg=TEXT, font=(SEMI, 10)).pack(side="left")
        tk.Label(head, text=tr("Klicken zum Kopieren"), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="right")
        self._rule(body, 8, 0)
        self._history_list(body, IW, 200).pack(fill="x")

    def _settings_page(self, body):
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, 14))
        KeyCap(head, tr("Zurück"), lambda: self.go("main"), 96).pack(side="left", padx=(0, 6))
        tk.Label(head, text=tr("Einstellungen"), bg=BG, fg=TEXT, font=(SEMI, 13)).pack(side="left")

        row = self._row(body, "Zum Diktieren gedrückt halten", pady=(0, 2))
        self.keycap = KeyCap(row, key_label(self.cfg["hotkey"]), self.capture_hotkey, 140)
        self.keycap.pack(side="right")
        hint_box = tk.Frame(body, bg=BG, height=36)
        hint_box.pack(fill="x", pady=(0, 6))
        hint_box.pack_propagate(False)
        self.hint = tk.Label(hint_box, bg=BG, fg=MUTED, font=(FONT, 9), wraplength=IW, justify="left", anchor="nw")
        self.hint.pack(fill="both", expand=True)

        self._row(body, "Modell", "Größer ist genauer, aber langsamer.", pady=(0, 6))
        Segmented(body, MODELS, self.cfg["model"], self.on_model, IW).pack(pady=(0, 12))
        row = self._row(body, "Gesprochene Sprache", pady=(0, 12))
        Segmented(row, LANGS, self.cfg["language"], self.on_lang, 210).pack(side="right")
        row = self._row(body, "Nachbearbeitung mit Ollama", "Entfernt Versprecher und Korrekturen.", pady=(0, 12))
        Toggle(row, self.cfg["ollama"], self.on_llm).pack(side="right")
        row = self._row(body, "Mit Windows starten", pady=(0, 0))
        self.tg_auto = Toggle(row, self.cfg["autostart"], self.on_autostart)
        self.tg_auto.pack(side="right")

        self._rule(body, 14, 14)
        row = self._row(body, "Sprache der App", pady=(0, 10))
        Segmented(row, sprache.CHOICES, self.cfg["ui_language"], self.on_app_lang, 238).pack(side="right")
        self._row(body, "Theme", pady=(0, 4))
        ThemeChips(body, THEMES, known_theme(self.cfg), self.on_theme, IW, 3).pack()
        self._rule(body, 10, 10)

        foot = tk.Frame(body, bg=BG)
        foot.pack(fill="x")
        tk.Label(foot, text=tr("Version {}").format(VERSION), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
        LinkButton(foot, "Beenden", self.quit).pack(side="right")

    def _history_list(self, parent, width, height):
        self.hist_canvas = tk.Canvas(parent, width=width, height=height, bg=BG, highlightthickness=0, yscrollincrement=20)
        self.hist_width = width
        self.hist_frame = tk.Frame(self.hist_canvas, bg=BG)
        self.hist_canvas.create_window(0, 0, window=self.hist_frame, anchor="nw", width=width)
        self.hist_frame.bind("<Configure>", lambda e: self.hist_canvas.configure(
            scrollregion=(0, 0, width, max(e.height, height))))
        self.root.bind_all("<MouseWheel>", self._wheel)
        self.empty = tk.Label(self.hist_frame, bg=BG, fg=MUTED, font=(FONT, 9), justify="left", anchor="w", wraplength=width,
                              text=tr("Noch keine Diktate. Halte die Taste oben gedrückt und sprich."))
        self.empty.pack(fill="x", pady=(12, 0))
        return self.hist_canvas

    def _fit_window(self):
        self.root.update_idletasks()
        width, h = WIN_W, self.root.winfo_reqheight()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{h}+{(sw - width) // 2}+{max(0, (sh - h) // 2 - 30)}")

    def _wheel(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        if self.page == "main" and w is not None and str(w).startswith(str(self.hist_canvas)):
            if self.hist_frame.winfo_height() > self.hist_canvas.winfo_height():
                self.hist_canvas.yview_scroll(-e.delta // 120, "units")

    def add_history(self, text, stamp=None):
        if stamp is None:
            stamp = time.strftime("%H:%M")
            self.history.insert(0, (text, stamp))
            del self.history[50:]
        if self.page != "main":
            return
        self.empty.pack_forget()
        wrap = tk.Frame(self.hist_frame, bg=BG, cursor="hand2")
        if self.hist_rows:
            wrap.pack(fill="x", before=self.hist_rows[0])
        else:
            wrap.pack(fill="x")
        self.hist_rows.insert(0, wrap)
        row = tk.Frame(wrap, bg=BG)
        row.pack(fill="x")
        when = tk.Label(row, text=stamp, bg=BG, fg=MUTED, font=(FONT, 9), width=7, anchor="nw")
        when.pack(side="left", anchor="n", pady=9, padx=(0, 0))
        shown = text if len(text) <= 180 else text[:179] + "…"
        body = tk.Label(row, text=shown, bg=BG, fg=TEXT, font=(FONT, 10), wraplength=self.hist_width - 80,
                        justify="left", anchor="w")
        body.pack(side="left", fill="x", expand=True, pady=9, padx=(0, 6))
        tk.Frame(wrap, bg=EDGE, height=1).pack(fill="x")
        parts = (row, when, body)

        def hover(on):
            for p in parts:
                p.configure(bg=SURFACE if on else BG)

        def copy(_):
            pyperclip.copy(text)
            when.configure(text=tr("Kopiert"), fg=GOOD)
            self.root.after(1200, lambda: when.winfo_exists() and when.configure(text=stamp, fg=MUTED))

        for p in parts:
            p.bind("<Enter>", lambda e: hover(True))
            p.bind("<Leave>", lambda e: hover(False))
            p.bind("<Button-1>", copy)
        while len(self.hist_rows) > 50:
            self.hist_rows.pop().destroy()
        self.hist_canvas.yview_moveto(0)

    def on_theme(self, value):
        self.cfg["theme"] = value
        save_config(self.cfg)
        self.rebuild()

    def on_lang(self, value):
        self.cfg["language"] = value
        save_config(self.cfg)

    def on_app_lang(self, value):
        self.cfg["ui_language"] = value
        save_config(self.cfg)
        self.rebuild()
        if getattr(self, "tray", None):
            self.tray.update_menu()

    def on_model(self, value):
        self.cfg["model"] = value
        save_config(self.cfg)
        self.set_state("loading")
        threading.Thread(target=self.engine.load_model, daemon=True).start()

    def on_llm(self, value):
        self.cfg["ollama"] = value
        save_config(self.cfg)

    def on_autostart(self, want):
        if set_autostart(want):
            self.cfg["autostart"] = want
            save_config(self.cfg)
        else:
            self.tg_auto.set(False)
            self.flash_hint(tr("Autostart ist nur unter Windows möglich."))

    def capture_hotkey(self):
        if self.capturing:
            return
        self.capturing = True
        self.unbind_hotkey()
        self.keycap.set(tr("Taste drücken"), active=True)
        self.show_hint(tr("Drück die neue Taste. Esc bricht ab."), TEXT)

        def wait():
            while True:
                e = keyboard.read_event()
                if e.event_type == keyboard.KEY_DOWN:
                    self.root.after(0, self._captured, (e.name or "").lower())
                    return
        threading.Thread(target=wait, daemon=True).start()

    def _captured(self, name):
        self.capturing = False
        rejected = name and name != "esc" and (len(name) == 1 or name in BLOCKED_KEYS)
        if name and name != "esc" and not rejected:
            self.cfg["hotkey"] = name
            save_config(self.cfg)
        self.keycap.set(key_label(self.cfg["hotkey"]))
        self.bind_hotkey()
        if rejected:
            self.flash_hint(tr("{} wird beim Tippen gebraucht. Wähle eine Taste wie Strg rechts oder Pause.").format(key_label(name)))
        else:
            self.show_hint()

    def unbind_hotkey(self):
        for h in self.hook_handles:
            try:
                keyboard.unhook(h)
            except Exception:
                pass
        self.hook_handles = []

    def bind_hotkey(self):
        self.unbind_hotkey()
        try:
            code, wanted = key_filter(self.cfg["hotkey"])
            self.hook_handles.append(keyboard.on_press_key(code, lambda e: wanted(e) and self.engine.start()))
            self.hook_handles.append(keyboard.on_release_key(code, lambda e: wanted(e) and self.engine.stop()))
        except Exception as e:
            self.events.put(("error", tr("Die Taste konnte nicht registriert werden: {}").format(e)))

    def start_tray(self):
        if not HAVE_TRAY:
            return
        menu = pystray.Menu(
            pystray.MenuItem(lambda item: tr("Öffnen"), lambda i, it: self.root.after(0, self.show_window), default=True),
            pystray.MenuItem(lambda item: tr("Beenden"), lambda i, it: self.root.after(0, self.quit)),
        )
        self.tray = pystray.Icon(APP_NAME, cookie_image(64), APP_NAME, menu)
        self.tray.run_detached()

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_close(self):
        if HAVE_TRAY and getattr(self, "tray", None):
            self.root.withdraw()
        else:
            self.quit()

    def default_hint(self):
        if self.state == "loading":
            return tr("Modell {} wird geladen. Beim ersten Start dauert das etwas länger.").format(self.cfg["model"])
        if self.page == "settings":
            return tr("Klick auf die Taste, um eine andere zu wählen.")
        return tr("{} gedrückt halten und sprechen").format(key_label(self.cfg["hotkey"])) + "\n" + tr(self.mic_name)

    def show_hint(self, msg=None, color=None):
        if self.hint_reset:
            self.root.after_cancel(self.hint_reset)
            self.hint_reset = None
        self.hint.configure(text=msg or self.default_hint(), fg=color or MUTED)

    def flash_hint(self, msg):
        self.show_hint(msg, BAD)
        self.hint_reset = self.root.after(5000, self.show_hint)

    def set_state(self, state, msg=None):
        self.state = state
        self.state_msg = msg
        if state == "rec":
            self.rec_since = time.time()
        if self.page == "main":
            self.screen.itemconfigure(self.status, text=tr(STATUS[state]), fill=BAD if state == "error" else LIST_TEXT)
            self.screen.itemconfigure(self.time, text="")
        if state == "done":
            self.done_until = time.time() + 1.2
        if state == "error":
            self.show_hint(msg or tr("Unbekannter Fehler."), BAD)
        elif state in ("loading", "idle") and not self.capturing and not self.hint_reset:
            self.show_hint()

    def tick(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "loading":
                    if self.state not in ("rec", "proc"):
                        self.set_state("loading")
                elif kind == "ready":
                    if self.engine.mic_error:
                        self.set_state("error", self.engine.mic_error)
                    elif self.state in ("loading", "error"):
                        self.set_state("idle")
                elif kind == "state":
                    self.set_state(data)
                elif kind == "mic":
                    self.mic_name = data if len(data) <= 30 else data[:29] + "…"
                    if self.state == "idle" and not self.capturing and not self.hint_reset:
                        self.show_hint()
                elif kind == "done":
                    self.last_text = data
                    self.add_history(data)
                    self.set_state("done")
                elif kind == "error":
                    self.set_state("error", data)
        except queue.Empty:
            pass

        if self.window_wanted():
            self.show_window()
        t = time.time()
        if self.state == "done" and t >= self.done_until:
            self.set_state("idle")
        if self.state in ("rec", "proc", "done"):
            self.overlay.show()
            self.overlay.draw(self.state, self.engine.level, t, self.last_text, t - self.rec_since)
        else:
            self.overlay.hide()
        if self.page == "main" and self.root.winfo_viewable():
            self.meter.update_level(self.engine.level, ACCENT if self.state == "rec" else self.meter.rest)
            if self.state == "rec":
                self.screen.itemconfigure(self.time, text=clock(t - self.rec_since))
        self.root.after(33, self.tick)

    def quit(self):
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        try:
            if getattr(self, "tray", None):
                self.tray.stop()
        except Exception:
            pass
        self.root.destroy()
        os._exit(0)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    window_wanted = claim_instance("--tray" not in sys.argv)
    if window_wanted:
        App(window_wanted).run()
