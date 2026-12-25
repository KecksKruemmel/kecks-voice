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

import geraet
import sprache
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
VERSION = "2.0"
FROZEN = getattr(sys, "frozen", False)
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "kecksvoice.json")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
SAMPLE_RATE = 16000
MIN_SECONDS = 0.4

DEFAULTS = {
    "hotkey": "right ctrl",
    "model": "small",
    "language": "auto",
    "ollama": False,
    "ollama_model": "llama3.2",
    "autostart": False,
    "theme": "dunkel",
    "style": "normal",
    "retro_theme": "geraet",
    "ui_language": "auto",
}
MODELS = [("tiny", "Tiny"), ("base", "Base"), ("small", "Small"), ("medium", "Medium"), ("large-v3", "Large")]
THEMES = [(key, values[0]) for key, values in themen.THEMES.items()] + [("glass", "Glas"), ("amethyst", "Amethyst")]
STYLES = [("normal", "Normal"), ("retro", "Retro")]
RETRO_THEMES = [(key, values[0]) for key, values in geraet.LOOKS.items()]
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
RETRO = None
LIST_BG, LIST_TEXT, LIST_MUTED, LIST_HOVER = BG, TEXT, MUTED, SURFACE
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
EASY_W, EASY_H, SIDE = 760, 584, 184
EASY_IW = EASY_W - SIDE - 8 - 2 * 22
IW = WIN_W - 2 * PAD
METER_SEGMENTS = 24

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


def fade(img, a):
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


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


def dot(size, color):
    S = size * SS
    img = Image.new("RGBA", (S, S), rgba(color, 0))
    ImageDraw.Draw(img).ellipse([0, 0, S - 1, S - 1], fill=rgba(color, 255))
    return down(img, size, size)


def check_mark(size, color):
    S = size * SS
    img = Image.new("RGBA", (S, S), rgba(color, 0))
    ImageDraw.Draw(img).line([(0.15 * S, 0.55 * S), (0.4 * S, 0.8 * S), (0.85 * S, 0.25 * S)],
                             fill=rgba(color, 255), width=int(S * 0.14), joint="curve")
    return down(img, size, size)


def blend(a, b, p):
    return tuple(int(x + (y - x) * p) for x, y in zip(rgb(a), rgb(b)))


def retro_palette(look):
    dark = look["dark"]
    return {
        "SURFACE": look["key"], "RAISED": look["key"], "HOVER": geraet.mix(look["key"], look["text"], 0.12),
        "LINE": geraet.mix(look["plate"], "#000000", 0.35 if dark else 0.2),
        "EDGE": geraet.mix(look["plate"], "#ffffff", 0.1 if dark else 0.5), "LIP": look["well"],
        "TEXT": look["text"], "MUTED": look["muted"], "ACCENT": look["accent"], "ON_ACCENT": "#1e130c",
        "GOOD": "#7fd68a" if dark else "#1f7a3a", "BAD": "#ff6b57" if dark else "#b3261a",
        "OV_BG": look["plate"], "OV_LINE": geraet.mix(look["plate"], "#ffffff", 0.22),
    }


def pick_fonts():
    have = set(tkfont.families())
    if not RETRO and {"Segoe UI Variable Text", "Segoe UI Variable Text Semibold"} <= have:
        return "Segoe UI Variable Text", "Segoe UI Variable Text Semibold"
    return "Segoe UI", "Segoe UI Semibold"


def plain_palette(theme):
    if theme in GLASS_THEMES:
        return {**(AMETHYST_PALETTE if theme == "amethyst" else KEKS_PALETTE), "BG": GLASS_BG, "WELL": GLASS_BG}
    _, plate, key, text, muted, accent, well, dark = themen.THEMES[theme]
    light = 0.3 * rgb(accent)[0] + 0.59 * rgb(accent)[1] + 0.11 * rgb(accent)[2] > 130
    return {
        "BG": plate, "WELL": well, "SURFACE": key, "RAISED": geraet.mix(key, text, 0.08), "HOVER": geraet.mix(key, text, 0.05),
        "LINE": geraet.mix(key, text, 0.09), "EDGE": geraet.mix(key, text, 0.2), "LIP": well, "TEXT": text, "MUTED": muted,
        "ACCENT": accent, "ON_ACCENT": "#1e130c" if light else "#ffffff", "GOOD": "#6fcf87" if dark else "#1f7a3a",
        "BAD": "#ff6b57" if dark else "#b3261a", "OV_BG": key, "OV_LINE": geraet.mix(key, text, 0.14),
    }


def known_theme(cfg):
    theme = cfg.get("theme")
    return theme if theme in dict(THEMES) else "dunkel"


def set_palette(cfg):
    global BG, WELL, OV_TEXT, OV_MUTED, OV_ACCENT, OV_GOOD, RETRO, LIST_BG, LIST_TEXT, LIST_MUTED, LIST_HOVER
    RETRO = cfg.get("retro_theme", "geraet") if cfg.get("style") == "retro" else None
    if RETRO:
        look = geraet.look(RETRO)
        BG = WELL = look["plate"]
        globals().update(retro_palette(look))
        LIST_BG, LIST_TEXT, LIST_MUTED = look["well"], "#ece9e4", "#96959c"
        LIST_HOVER = geraet.mix(look["well"], "#ffffff", 0.08)
    else:
        globals().update(plain_palette(known_theme(cfg)))
        LIST_BG, LIST_TEXT, LIST_MUTED, LIST_HOVER = SURFACE, TEXT, MUTED, HOVER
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
    text = re.sub(FILLERS.get(lang, FILLERS["en"]), "", text, flags=re.IGNORECASE)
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
    old = None
    try:
        old = pyperclip.paste()
    except Exception:
        pass
    pyperclip.copy(text)
    time.sleep(0.05)
    keyboard.send("ctrl+v")
    time.sleep(0.15)
    if old is not None:
        try:
            pyperclip.copy(old)
        except Exception:
            pass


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

    def load_model(self):
        self.model = None
        self.events.put(("loading", self.cfg["model"]))
        try:
            self.model = WhisperModel(self.cfg["model"], device="cpu", compute_type="int8")
            self.events.put(("ready", None))
        except Exception as e:
            self.events.put(("error", tr("Das Modell konnte nicht geladen werden: {}").format(e)))

    def start_audio(self):
        try:
            self.stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=self._cb
            )
            self.stream.start()
            self.events.put(("mic", sd.query_devices(kind="input")["name"]))
        except Exception as e:
            self.events.put(("error", tr("Kein Mikrofon verfügbar: {}").format(e)))
        threading.Thread(target=self._worker, daemon=True).start()

    def _cb(self, indata, frames, t, status):
        rms = float(np.sqrt(np.mean(indata ** 2)))
        self.level = min(1.0, rms * 14)
        if self.recording:
            self.frames.append(indata.copy())

    def start(self):
        if self.model is None:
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
                    paste(text)
                    self.events.put(("done", text))
                else:
                    self.events.put(("state", "idle"))
            except Exception as e:
                self.events.put(("error", tr("Fehler bei der Erkennung: {}").format(e)))


class Overlay:
    W, H = 300, 52
    BARS = 24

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
        self.rec_dot = dot(10, BAD)
        self.check = check_mark(14, OV_GOOD)
        self.case = self._case() if RETRO else None

    def _case(self):
        W, H = self.W, self.H
        big = Image.new("RGBA", (W * SS, H * SS), rgba(KEY, 255))
        d = ImageDraw.Draw(big)
        d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=10 * SS, fill=rgb(LINE))
        d.rounded_rectangle([0, 0, W * SS - 1, (H - 1) * SS - 1], radius=10 * SS, fill=rgb(OV_LINE))
        d.rounded_rectangle([SS, SS, (W - 1) * SS - 1, (H - 1) * SS - 1], radius=9 * SS, fill=rgb(OV_BG))
        img = down(big, W, H)
        for x in (5, W - 21):
            img.alpha_composite(geraet.screw(16), (x, H // 2 - 8))
        img.alpha_composite(geraet.well(W - 58, H - 20, LIST_BG), (24, 5))
        return img

    def _draw_retro(self, state, t, text):
        cy = self.H // 2
        img = self.case.copy()
        d = ImageDraw.Draw(img)
        if state == "rec":
            for i, v in enumerate(self.bars):
                x = 148 + i * 5
                lit = 1 + round(min(1.0, v * 1.3) * 6)
                for n in range(7):
                    color = (BAD if n > 5 else OV_ACCENT) if n < lit else geraet.mix(LIST_BG, "#ffffff", 0.1)
                    d.rectangle([x, cy + 9 - n * 3, x + 3, cy + 10 - n * 3], fill=rgb(color))
        elif state == "proc":
            for i in range(3):
                a = 0.2 + 0.8 * max(0.0, math.sin(t * 6 - i * 0.8))
                img.alpha_composite(geraet.lamp(18, OV_ACCENT, round(a, 1)), (200 + i * 18, cy - 9))
        if state in ("rec", "done"):
            power = round(0.55 + 0.45 * math.sin(t * 6), 1) if state == "rec" else 1.0
            img.alpha_composite(geraet.lamp(20, BAD if state == "rec" else "#7fd68a", power), (34, cy - 10))
        self.photo = ImageTk.PhotoImage(img)
        self.c.delete("all")
        self.c.create_image(0, 0, image=self.photo, anchor="nw")
        if state == "done":
            self.c.create_text(60, cy, text=text if len(text) <= 24 else text[:23] + "…", fill=LIST_TEXT, anchor="w", font=(FONT, 10))
        else:
            label = "Aufnahme" if state == "rec" else "Wird verarbeitet"
            self.c.create_text(60 if state == "rec" else 42, cy, text=geraet.spaced(tr(label)), fill=OV_ACCENT,
                               anchor="w", font=(SEMI, 8))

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

    def draw(self, state, level, t, text=""):
        if RETRO:
            if state == "rec":
                self.bars.append(level)
            self._draw_retro(state, t, text)
            return
        W, H = self.W, self.H
        cy = H / 2
        img = Image.new("RGBA", (W * SS, H * SS), rgba(KEY, 255))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=H * SS // 2, fill=rgb(OV_LINE))
        d.rounded_rectangle([SS, SS, (W - 1) * SS - 1, (H - 1) * SS - 1],
                            radius=(H - 2) * SS // 2, fill=rgb(OV_BG))
        if state == "rec":
            self.bars.append(level)
            x = 136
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
        frame = down(img, W, H)
        if state == "rec":
            frame.alpha_composite(fade(self.rec_dot, 0.55 + 0.45 * math.sin(t * 6)), (22, int(cy - 5)))
        elif state == "done":
            frame.alpha_composite(self.check, (20, int(cy - 7)))
        self.photo = ImageTk.PhotoImage(frame)

        c = self.c
        c.delete("all")
        c.create_image(0, 0, image=self.photo, anchor="nw")
        if state == "rec":
            c.create_text(42, cy, text=tr("Aufnahme"), fill=OV_TEXT, anchor="w", font=(SEMI, 10))
        elif state == "proc":
            c.create_text(24, cy, text=tr("Wird verarbeitet"), fill=OV_TEXT, anchor="w", font=(SEMI, 10))
        elif state == "done":
            preview = text if len(text) <= 32 else text[:31] + "…"
            c.create_text(42, cy, text=preview, fill=OV_TEXT, anchor="w", font=(FONT, 10))


class Segmented(tk.Canvas):
    def __init__(self, master, options, value, command, width):
        self.H = 40 if RETRO else 30
        super().__init__(master, width=width, height=self.H, bg=master.cget("bg"), highlightthickness=0, cursor="hand2")
        self.options, self.value, self.command, self.w = [(key, tr(label)) for key, label in options], value, command, width
        self.hover = None
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", lambda e: self._set_hover(self._idx(e.x)))
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self._draw()

    def _idx(self, x):
        return max(0, min(len(self.options) - 1, int(x / (self.w / len(self.options)))))

    def _set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self._draw()

    def _click(self, e):
        v = self.options[self._idx(e.x)][0]
        if v != self.value:
            self.value = v
            self._draw()
            self.command(v)

    def _draw_retro(self):
        n, h, gap = len(self.options), self.H, 5
        sw = (self.w - 2 * gap + gap) // n
        img = Image.new("RGBA", (self.w, h), rgba(BG, 255))
        spots = []
        for i, (v, _) in enumerate(self.options):
            on, x = v == self.value, gap + i * sw
            plate = geraet.key(sw - gap, h - 10, HOVER if i == self.hover and not on else RAISED, down=on, glow=ACCENT if on else None)
            img.alpha_composite(plate, (x - 5, 0))
            spots.append(x + (sw - gap) / 2)
        self.photo = ImageTk.PhotoImage(img)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        for x, (v, label) in zip(spots, self.options):
            on = v == self.value
            face, size = SEMI if on else FONT, 9
            while size > 6 and tkfont.Font(family=face, size=size).measure(label) > sw - gap - 8:
                size -= 1
            self.create_text(x, h / 2, text=label, fill=TEXT if on else MUTED, font=(face, size))

    def _draw(self):
        if RETRO:
            self._draw_retro()
            return
        n, h = len(self.options), self.H
        sw = self.w / n
        sel = next((i for i, (v, _) in enumerate(self.options) if v == self.value), 0)
        img = Image.new("RGBA", (self.w * SS, h * SS), rgba(SURFACE, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, self.w * SS - 1, h * SS - 1], radius=RADIUS * SS, fill=rgba(WELL if WELL != SURFACE else RAISED, 255), outline=rgba(LINE, 255), width=SS)
        x0, x1 = (sel * sw + 2) * SS, ((sel + 1) * sw - 2) * SS
        d.rounded_rectangle([x0, 2 * SS, x1, (h - 2) * SS], radius=(RADIUS - 2) * SS,
                            fill=rgba(RAISED, 255), outline=rgba(EDGE, 255), width=SS)
        self.photo = ImageTk.PhotoImage(down(img, self.w, h))
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        for i, (_, label) in enumerate(self.options):
            fg = TEXT if i == sel else (TEXT if i == self.hover else MUTED)
            self.create_text((i + 0.5) * sw, h / 2, text=label, fill=fg, font=(SEMI if i == sel else FONT, 9))


class Toggle(tk.Canvas):
    def __init__(self, master, value, command):
        self.W, self.H = (54, 32) if RETRO else (36, 20)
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
        W, H, p = self.W, self.H, self.pos
        if RETRO:
            self.photo = ImageTk.PhotoImage(geraet.switch(W - 8, H - 8, round(p, 2), RETRO))
            self.delete("all")
            self.create_image(0, 0, image=self.photo, anchor="nw")
            return
        track = tuple(int(a + (b - a) * p) for a, b in zip(rgb(EDGE), rgb(ACCENT)))
        img = Image.new("RGBA", (W * SS, H * SS), track + (0,))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=H * SS // 2, fill=track + (255,))
        k = H - 6
        x = 3 + p * (W - H)
        d.ellipse([x * SS, 3 * SS, (x + k) * SS, (3 + k) * SS], fill=(255, 255, 255, 255))
        self.photo = ImageTk.PhotoImage(down(img, W, H))
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")


class KeyCap(tk.Canvas):
    H = 44

    def __init__(self, master, text, command):
        super().__init__(master, height=self.H + 3, bg=master.cget("bg"), highlightthickness=0, cursor="hand2")
        self.font = tkfont.Font(family=SEMI, size=12)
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
        h = self.H
        w = 160
        self.configure(width=w)
        if RETRO:
            img = Image.new("RGBA", (w, h + 3), rgba(BG, 255))
            img.alpha_composite(geraet.key(w - 10, h - 7, HOVER if self.hover else RAISED, down=self.active, glow=ACCENT if self.active else None), (0, 0))
            img.alpha_composite(geraet.lamp(18, ACCENT, 1.0 if self.active else 0.0), (13, 14))
            self.photo = ImageTk.PhotoImage(img)
            self.delete("all")
            self.create_image(0, 0, image=self.photo, anchor="nw")
            self.create_text(w / 2 + 10, h / 2 + 1, text=self.text, fill=TEXT, font=(SEMI, 10))
            return
        face = ACCENT if self.active else (HOVER if self.hover else RAISED)
        img = Image.new("RGBA", (w * SS, (h + 3) * SS), rgba(EDGE, 0))
        d = ImageDraw.Draw(img)
        r = RADIUS * SS
        d.rounded_rectangle([0, 2 * SS, w * SS - 1, (h + 2) * SS - 1], radius=r, fill=rgba(EDGE, 255))
        d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=r, fill=rgba(face, 255),
                            outline=rgba(EDGE, 255), width=SS)
        self.photo = ImageTk.PhotoImage(down(img, w, h + 3))
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        self.create_text(w / 2, h / 2, text=self.text, fill=ON_ACCENT if self.active else TEXT, font=self.font)


class Meter(tk.Canvas):
    def __init__(self, master, segments=METER_SEGMENTS, seg_w=4, gap=2, height=14):
        width = segments * (seg_w + gap) - gap
        pad = 10 if RETRO else 0
        self.off = geraet.mix(LIST_BG, "#ffffff", 0.12) if RETRO else RAISED
        super().__init__(master, width=width + 2 * pad, height=height + 2 * pad, bg=master.cget("bg"), highlightthickness=0)
        if RETRO:
            self.photo = ImageTk.PhotoImage(geraet.well(width + pad, height + pad, LIST_BG))
            self.create_image(0, 0, image=self.photo, anchor="nw")
        self.items = [self.create_rectangle(pad + i * (seg_w + gap), pad, pad + i * (seg_w + gap) + seg_w, pad + height,
                                            fill=self.off, outline="") for i in range(segments)]
        self.shown = -1
        self.peak = 0.0

    def update_level(self, level, color):
        self.peak = max(level, self.peak * 0.85)
        n = round(min(1.0, self.peak * 1.4) * len(self.items))
        key = (n, color)
        if key == self.shown:
            return
        self.shown = key
        for i, item in enumerate(self.items):
            self.itemconfigure(item, fill=color if i < n else self.off)


def rounded(w, h, radius, fill, line=None):
    img = Image.new("RGBA", (w * SS, h * SS), rgba(line or fill, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=radius * SS, fill=rgba(line or fill, 255))
    if line:
        d.rounded_rectangle([SS, SS, (w - 1) * SS - 1, (h - 1) * SS - 1], radius=(radius - 1) * SS, fill=rgba(fill, 255))
    return down(img, w, h)


def sign_font(size):
    family = "Segoe Fluent Icons" if "Segoe Fluent Icons" in tkfont.families() else "Segoe MDL2 Assets"
    return (family, size)


class NavItem(tk.Canvas):
    H = 34

    def __init__(self, master, sign, text, command, width):
        super().__init__(master, width=width, height=self.H, bg=WELL, highlightthickness=0, cursor="hand2")
        self.sign, self.text, self.w = sign, tr(text), width
        self.hover = self.on = False
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.show(hover=True))
        self.bind("<Leave>", lambda e: self.show(hover=False))
        self.show()

    def show(self, on=None, hover=None):
        self.on = self.on if on is None else on
        self.hover = self.hover if hover is None else hover
        self.delete("all")
        if self.on or self.hover:
            self.photo = ImageTk.PhotoImage(rounded(self.w, self.H, 7, geraet.mix(WELL, TEXT, 0.09 if self.on else 0.05)))
            self.create_image(0, 0, image=self.photo, anchor="nw")
        ink = TEXT if self.on or self.hover else MUTED
        self.create_text(18, self.H / 2 + 1, text=self.sign, fill=ink, font=sign_font(11))
        self.create_text(36, self.H / 2, text=self.text, fill=ink, anchor="w", font=(SEMI if self.on else FONT, 10))


class Card(tk.Frame):

    def __init__(self, master, width, height, fill=None, line=None, radius=10, pad=(16, 0)):
        fill = fill or SURFACE
        super().__init__(master, bg=master.cget("bg"), width=width, height=height)
        self.pack_propagate(False)
        self.photo = ImageTk.PhotoImage(rounded(width, height, radius, fill, line or LINE))
        tk.Label(self, image=self.photo, bg=master.cget("bg"), bd=0).place(x=0, y=0)
        self.inner = tk.Frame(self, bg=fill)
        self.inner.place(x=pad[0], y=max(1, pad[1]), width=width - 2 * pad[0], height=height - 2 * max(1, pad[1]))


class ThemeTile(tk.Canvas):
    W, H = 122, 84

    def __init__(self, master, key, name, on, command):
        super().__init__(master, width=self.W, height=self.H, bg=BG, highlightthickness=0, cursor="hand2")
        self.colors, self.name, self.on = plain_palette(key), tr(name), on
        self.bind("<Button-1>", lambda e: command(key))
        self.bind("<Enter>", lambda e: self._draw(True))
        self.bind("<Leave>", lambda e: self._draw(False))
        self._draw(False)

    def _draw(self, hover):
        c, w, h = self.colors, self.W, 62
        img = Image.new("RGBA", (w * SS, h * SS), rgba(BG, 0))
        d = ImageDraw.Draw(img)

        def box(x0, y0, x1, y1, r, name):
            d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=r * SS, fill=rgb(c[name]) + (255,))
        ring = ACCENT if self.on else (MUTED if hover else EDGE)
        edge = 2 if self.on else 1
        d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=8 * SS, fill=rgba(ring, 255))
        box(edge, edge, w - edge, h - edge, 7, "WELL")
        box(34, edge, w - edge, h - edge, 7, "BG")
        for i, length in enumerate((18, 14, 18)):
            box(8, 12 + i * 8, 8 + length, 15 + i * 8, 1, "TEXT" if i == 0 else "MUTED")
        box(42, 9, w - 9, h - 9, 4, "SURFACE")
        box(49, 16, 80, 19, 1, "TEXT")
        box(49, 23, 70, 26, 1, "MUTED")
        box(w - 34, h - 24, w - 16, h - 16, 3, "ACCENT")
        self.photo = ImageTk.PhotoImage(down(img, w, h))
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        self.create_text(2, 74, text=self.name, anchor="w", fill=TEXT if self.on else MUTED, font=(SEMI if self.on else FONT, 9))


class LinkButton(tk.Label):
    def __init__(self, master, text, command):
        super().__init__(master, text=tr(text), bg=master.cget("bg"), fg=MUTED, font=(FONT, 9), cursor="hand2")
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.configure(fg=TEXT))
        self.bind("<Leave>", lambda e: self.configure(fg=MUTED))


STATUS = {
    "loading": ("MUTED", "Modell wird geladen"),
    "idle": ("GOOD", "Bereit"),
    "rec": ("BAD", "Aufnahme"),
    "proc": ("ACCENT", "Wird verarbeitet"),
    "done": ("GOOD", "Eingefügt"),
    "error": ("BAD", "Fehler"),
}


class App:
    def __init__(self):
        self.cfg = load_config()
        self.events = queue.Queue()
        self.engine = Engine(self.cfg, self.events)
        self.state = "loading"
        self.done_until = 0.0
        self.hook_handles = []
        self.capturing = False
        self.hist_rows = []
        self.dots = {}
        self.screws = []
        self.hint_reset = None
        self.last_text = ""
        self.state_msg = None
        self.history = []
        self.mic_name = "Mikrofon wird gesucht"
        self.body = None
        self.page = "diktat"
        self.navs = {}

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
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x", pady=(top, 0))
        tk.Frame(parent, bg=EDGE, height=1).pack(fill="x", pady=(0, bottom - 1))

    def _heading(self, parent, text, note=None):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x", pady=(0, 10))
        tk.Label(row, text=geraet.spaced(tr(text)), bg=BG, fg=TEXT, font=(SEMI, 8)).pack(side="left")
        if note:
            tk.Label(row, text=tr(note), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="right")
        return row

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
        glass = not RETRO and known_theme(self.cfg) in GLASS_THEMES
        self.dots = {}
        if self.body is not None:
            self.body.destroy()
        for old in self.screws:
            old.destroy()
        self.screws = []
        self.root.configure(bg=WELL)
        self.hist_rows = []
        self.navs = {}
        self._build() if RETRO else self._build_easy()
        for text, stamp in reversed(self.history):
            self.add_history(text, stamp)
        self.set_state(self.state, self.state_msg)
        self.root.update_idletasks()
        self.root.geometry(f"{WIN_W}x{self.root.winfo_reqheight()}" if RETRO else f"{EASY_W}x{EASY_H}")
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
        self.screw = ImageTk.PhotoImage(geraet.screw(18))
        for x, y, corner in ((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se")):
            head = tk.Label(self.root, image=self.screw, bg=BG, bd=0)
            head.place(relx=x, rely=y, x=4 - 8 * x, y=4 - 8 * y, anchor=corner)
            self.screws.append(head)

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        self.logo_photo = ImageTk.PhotoImage(cookie_image(22))
        tk.Label(head, image=self.logo_photo, bg=BG).pack(side="left")
        tk.Label(head, text=APP_NAME, bg=BG, fg=TEXT, font=(SEMI, 12)).pack(side="left", padx=(8, 0))
        self.status = tk.Label(head, bg=BG, fg=TEXT, font=(FONT, 9))
        self.status.pack(side="right")
        self.status_dot = tk.Label(head, bg=BG)
        self.status_dot.pack(side="right", padx=(0, 6))
        self._rule(body, 14, 18)

        tk.Label(body, text=tr("Zum Diktieren gedrückt halten"), bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w")
        key_row = tk.Frame(body, bg=BG)
        key_row.pack(fill="x", pady=(6, 0))
        self.keycap = KeyCap(key_row, key_label(self.cfg["hotkey"]), self.capture_hotkey)
        self.keycap.pack(side="left")
        mic = tk.Frame(key_row, bg=BG)
        mic.pack(side="right", pady=(4, 0))
        self.meter = Meter(mic)
        self.meter.pack(anchor="e")
        self.mic_label = tk.Label(mic, text=tr(self.mic_name), bg=BG, fg=MUTED, font=(FONT, 8),
                                  anchor="e")
        self.mic_label.pack(anchor="e", pady=(5, 0))
        hint_box = tk.Frame(body, bg=BG, height=44)
        hint_box.pack(fill="x", pady=(8, 0))
        hint_box.pack_propagate(False)
        self.hint = tk.Label(hint_box, bg=BG, fg=MUTED, font=(FONT, 9), wraplength=IW, justify="left",
                             anchor="nw")
        self.hint.pack(fill="both", expand=True)
        self._rule(body, 10, 16)

        self._heading(body, "Letzte Diktate", "Klicken zum Kopieren")
        shell = tk.Canvas(body, width=IW, height=140, bg=BG, highlightthickness=0)
        shell.pack(fill="x")
        self.shell_photo = ImageTk.PhotoImage(geraet.well(IW - 10, 130, LIST_BG))
        shell.create_image(0, 0, image=self.shell_photo, anchor="nw")
        shell.create_window(13, 13, window=self._history_list(shell, IW - 26, 114), anchor="nw")
        self._rule(body, 10, 16)

        self._heading(body, "Einstellungen")
        row = self._row(body, "Stil", pady=(0, 10))
        Segmented(row, STYLES, self.cfg.get("style", "normal"), self.on_style, 150).pack(side="right")
        self._row(body, "Gehäuse", pady=(0, 4))
        Segmented(body, RETRO_THEMES, RETRO, self.on_theme, IW).pack(pady=(0, 12))
        row = self._row(body, "Gesprochene Sprache", pady=(0, 10))
        Segmented(row, LANGS, self.cfg["language"], self.on_lang, 210).pack(side="right")
        row = self._row(body, "Sprache der App")
        Segmented(row, sprache.CHOICES, self.cfg["ui_language"], self.on_app_lang, 238).pack(side="right")
        self._row(body, "Modell", "Größer ist genauer, aber langsamer.", pady=(0, 8))
        Segmented(body, MODELS, self.cfg["model"], self.on_model, IW).pack(pady=(0, 16))
        row = self._row(body, "Nachbearbeitung mit Ollama", "Entfernt Versprecher und Korrekturen.")
        Toggle(row, self.cfg["ollama"], self.on_llm).pack(side="right")
        row = self._row(body, "Mit Windows starten", "Startet minimiert im Infobereich.", pady=(0, 0))
        self.tg_auto = Toggle(row, self.cfg["autostart"], self.on_autostart)
        self.tg_auto.pack(side="right")
        self._rule(body, 18, 12)

        foot = tk.Frame(body, bg=BG)
        foot.pack(fill="x")
        tk.Label(foot, text=tr("Version {}").format(VERSION), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="left")
        LinkButton(foot, "Beenden", self.quit).pack(side="right")

    def _history_list(self, parent, width, height):
        self.hist_canvas = tk.Canvas(parent, width=width, height=height, bg=LIST_BG, highlightthickness=0, yscrollincrement=20)
        self.hist_width = width
        self.hist_frame = tk.Frame(self.hist_canvas, bg=LIST_BG)
        self.hist_canvas.create_window(0, 0, window=self.hist_frame, anchor="nw", width=width)
        self.hist_frame.bind("<Configure>", lambda e: self.hist_canvas.configure(
            scrollregion=(0, 0, width, max(e.height, height))))
        self.root.bind_all("<MouseWheel>", self._wheel)
        self.empty = tk.Label(self.hist_frame, bg=LIST_BG, fg=LIST_MUTED, font=(FONT, 9), justify="left", anchor="w", wraplength=width,
                              text=tr("Noch keine Diktate. Halte die Taste oben gedrückt und sprich."))
        self.empty.pack(fill="x", pady=(4, 0) if RETRO else 12)
        return self.hist_canvas

    def _build_easy(self):
        body = self.body = tk.Frame(self.root, bg=WELL)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, bg=WELL, width=SIDE)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        head = tk.Frame(side, bg=WELL)
        head.pack(fill="x", padx=18, pady=(14, 18))
        self.logo_photo = ImageTk.PhotoImage(cookie_image(22))
        tk.Label(head, image=self.logo_photo, bg=WELL).pack(side="left")
        tk.Label(head, text=APP_NAME, bg=WELL, fg=TEXT, font=(SEMI, 11)).pack(side="left", padx=(8, 0))
        for key, sign, name in (("diktat", "\ue720", "Diktat"), ("einstellungen", "\ue713", "Einstellungen"), ("aussehen", "\ue771", "Aussehen")):
            self.navs[key] = NavItem(side, sign, name, lambda k=key: self.open_page(k), SIDE - 20)
            self.navs[key].pack(pady=(0, 2))
        NavItem(side, "\ue7e8", "Beenden", self.quit, SIDE - 20).pack(side="bottom", pady=(0, 10))
        state = tk.Frame(side, bg=WELL)
        state.pack(side="bottom", fill="x", padx=20, pady=(0, 10))
        self.status_dot = tk.Label(state, bg=WELL)
        self.status_dot.pack(side="left", padx=(4, 8))
        self.status = tk.Label(state, bg=WELL, fg=MUTED, font=(FONT, 9))
        self.status.pack(side="left")

        sheet = Card(body, EASY_W - SIDE - 8, EASY_H - 8, fill=BG, line=geraet.mix(BG, TEXT, 0.08), radius=11, pad=(22, 14))
        sheet.pack(side="left", anchor="nw")
        self.pages = {}
        for key, build in (("diktat", self._page_dictate), ("einstellungen", self._page_settings), ("aussehen", self._page_look)):
            self.pages[key] = tk.Frame(sheet.inner, bg=BG)
            build(self.pages[key])
        self.open_page(self.page)

    def open_page(self, key):
        self.page = key
        for name, page in self.pages.items():
            self.navs[name].show(on=name == key)
            if name == key:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()

    def _title(self, page, title, sub):
        tk.Label(page, text=tr(title), bg=BG, fg=TEXT, font=(SEMI, 14)).pack(anchor="w")
        tk.Label(page, text=tr(sub), bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(0, 12))

    def _label(self, page, text, top=16, note=None):
        row = tk.Frame(page, bg=BG)
        row.pack(fill="x", pady=(top, 7))
        tk.Label(row, text=tr(text), bg=BG, fg=TEXT, font=(SEMI, 10)).pack(side="left")
        if note:
            tk.Label(row, text=tr(note), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side="right")

    def _lines(self, page, rows):
        high = 58
        card = Card(page, EASY_IW, high * len(rows) + 2)
        card.pack(anchor="w")
        made = []
        for i, (title, sub, build) in enumerate(rows):
            line = tk.Frame(card.inner, bg=SURFACE, height=high)
            line.pack(fill="x")
            line.pack_propagate(False)
            if i:
                tk.Frame(line, bg=LINE, height=1).pack(fill="x", side="top")
            words = tk.Frame(line, bg=SURFACE)
            words.pack(side="left")
            tk.Label(words, text=tr(title), bg=SURFACE, fg=TEXT, font=(FONT, 10), pady=0).pack(anchor="w")
            tk.Label(words, text=tr(sub), bg=SURFACE, fg=MUTED, font=(FONT, 9), pady=0).pack(anchor="w")
            part = build(line)
            part.pack(side="right")
            made.append(part)
        return made

    def _page_dictate(self, page):
        self._title(page, "Diktat", "Taste halten, sprechen, loslassen. Der Text landet dort, wo du gerade schreibst.")
        card = Card(page, EASY_IW, 128, pad=(18, 14))
        card.pack(anchor="w")
        top = tk.Frame(card.inner, bg=SURFACE)
        top.pack(fill="x")
        left = tk.Frame(top, bg=SURFACE)
        left.pack(side="left")
        tk.Label(left, text=tr("Zum Diktieren gedrückt halten"), bg=SURFACE, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(0, 6))
        self.keycap = KeyCap(left, key_label(self.cfg["hotkey"]), self.capture_hotkey)
        self.keycap.pack(anchor="w")
        mic = tk.Frame(top, bg=SURFACE)
        mic.pack(side="right", anchor="s")
        self.meter = Meter(mic, segments=34)
        self.meter.pack(anchor="e")
        self.mic_label = tk.Label(mic, text=tr(self.mic_name), bg=SURFACE, fg=MUTED, font=(FONT, 9))
        self.mic_label.pack(anchor="e", pady=(6, 0))
        self.hint = tk.Label(card.inner, bg=SURFACE, fg=MUTED, font=(FONT, 9), wraplength=EASY_IW - 40, justify="left", anchor="w")
        self.hint.pack(fill="x", side="bottom")
        self._label(page, "Letzte Diktate", note="Klicken zum Kopieren")
        page.update_idletasks()
        high = EASY_H - 8 - 28 - page.winfo_reqheight()
        shell = Card(page, EASY_IW, high, pad=(12, 8))
        shell.pack(anchor="w")
        self._history_list(shell.inner, EASY_IW - 24, high - 16).pack()

    def _page_settings(self, page):
        self._title(page, "Einstellungen", "Sprache, Modell und Start")
        self._label(page, "Erkennung", 0)
        self._lines(page, [
            ("Gesprochene Sprache", "Auto erkennt sie selbst", lambda at: Segmented(at, LANGS, self.cfg["language"], self.on_lang, 240)),
            ("Modell", "Größer ist genauer, aber langsamer", lambda at: Segmented(at, MODELS, self.cfg["model"], self.on_model, 296)),
            ("Nachbearbeitung mit Ollama", "Entfernt Versprecher und Korrekturen", lambda at: Toggle(at, self.cfg["ollama"], self.on_llm)),
        ])
        self._label(page, "Programm")
        self.tg_auto = self._lines(page, [
            ("Sprache der App", "Auto nimmt die Sprache von Windows", lambda at: Segmented(at, sprache.CHOICES, self.cfg["ui_language"], self.on_app_lang, 266)),
            ("Mit Windows starten", "Startet minimiert im Infobereich", lambda at: Toggle(at, self.cfg["autostart"], self.on_autostart)),
        ])[1]
        tk.Label(page, text=tr("KecksVoice {}. Alles läuft auf deinem PC, nichts wird hochgeladen.").format(VERSION), bg=BG, fg=MUTED,
                 font=(FONT, 9)).pack(side="bottom", anchor="w")

    def _page_look(self, page):
        self._title(page, "Aussehen", "Glas und Amethyst brauchen Windows 11")
        self._lines(page, [
            ("Stil", "Retro ist das Gerät mit Schrauben und Tasten", lambda at: Segmented(at, STYLES, "normal", self.on_style, 150)),
        ])
        self._label(page, "Theme", 14)
        grid = tk.Frame(page, bg=BG)
        grid.pack(anchor="w")
        chosen = known_theme(self.cfg)
        for i, (key, name) in enumerate(THEMES):
            ThemeTile(grid, key, name, key == chosen, self.on_theme).grid(row=i // 4, column=i % 4, padx=(0, 12 if i % 4 < 3 else 0), pady=(0, 6))

    def _fit_window(self):
        self.root.update_idletasks()
        width, h = (WIN_W, self.root.winfo_reqheight()) if RETRO else (EASY_W, EASY_H)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{h}+{(sw - width) // 2}+{max(0, (sh - h) // 2 - 30)}")

    def _wheel(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        if w is not None and str(w).startswith(str(self.hist_canvas)):
            if self.hist_frame.winfo_height() > self.hist_canvas.winfo_height():
                self.hist_canvas.yview_scroll(-e.delta // 120, "units")

    def add_history(self, text, stamp=None):
        if stamp is None:
            stamp = time.strftime("%H:%M")
            self.history.insert(0, (text, stamp))
            del self.history[50:]
        self.empty.pack_forget()
        wrap = tk.Frame(self.hist_frame, bg=LIST_BG, cursor="hand2")
        if self.hist_rows:
            wrap.pack(fill="x", before=self.hist_rows[0])
        else:
            wrap.pack(fill="x")
        self.hist_rows.insert(0, wrap)
        row = tk.Frame(wrap, bg=LIST_BG)
        row.pack(fill="x")
        when = tk.Label(row, text=stamp, bg=LIST_BG, fg=LIST_MUTED, font=(FONT, 9), width=7, anchor="nw")
        when.pack(side="left", anchor="n", pady=7, padx=(6, 0))
        shown = text if len(text) <= 180 else text[:179] + "…"
        body = tk.Label(row, text=shown, bg=LIST_BG, fg=LIST_TEXT, font=(FONT, 10), wraplength=self.hist_width - (80 if RETRO else 92),
                        justify="left", anchor="w")
        body.pack(side="left", fill="x", expand=True, pady=7, padx=(0, 6))
        tk.Frame(wrap, bg=LIST_HOVER if RETRO else LINE, height=1).pack(fill="x")
        parts = (row, when, body)

        def hover(on):
            for p in parts:
                p.configure(bg=LIST_HOVER if on else LIST_BG)

        def copy(_):
            pyperclip.copy(text)
            when.configure(text=tr("Kopiert"), fg="#7fd68a" if RETRO else GOOD)
            self.root.after(1200, lambda: when.winfo_exists() and when.configure(text=stamp, fg=LIST_MUTED))

        for p in parts:
            p.bind("<Enter>", lambda e: hover(True))
            p.bind("<Leave>", lambda e: hover(False))
            p.bind("<Button-1>", copy)
        while len(self.hist_rows) > 50:
            self.hist_rows.pop().destroy()
        self.hist_canvas.yview_moveto(0)

    def on_style(self, value):
        self.cfg["style"] = value
        save_config(self.cfg)
        self.rebuild()

    def on_theme(self, value):
        self.cfg["retro_theme" if RETRO else "theme"] = value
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
            k = self.cfg["hotkey"]
            self.hook_handles.append(keyboard.on_press_key(k, lambda e: self.engine.start()))
            self.hook_handles.append(keyboard.on_release_key(k, lambda e: self.engine.stop()))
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
        return tr("Klick auf die Taste, um eine andere zu wählen.")

    def show_hint(self, msg=None, color=None):
        if self.hint_reset:
            self.root.after_cancel(self.hint_reset)
            self.hint_reset = None
        self.hint.configure(text=msg or self.default_hint(), fg=color or MUTED)

    def flash_hint(self, msg):
        if self.navs:
            self.open_page("diktat")
        self.show_hint(msg, BAD)
        self.hint_reset = self.root.after(5000, self.show_hint)

    def set_state(self, state, msg=None):
        self.state = state
        self.state_msg = msg
        name, title = STATUS[state]
        color = globals()[name]
        if color not in self.dots:
            self.dots[color] = ImageTk.PhotoImage(geraet.lamp(18, color) if RETRO else dot(8, color))
        self.status_dot.configure(image=self.dots[color])
        self.status.configure(text=tr(title))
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
                    self.set_state("loading")
                elif kind == "ready":
                    self.set_state("idle")
                elif kind == "state":
                    self.set_state(data)
                elif kind == "mic":
                    self.mic_name = data if len(data) <= 30 else data[:29] + "…"
                    self.mic_label.configure(text=self.mic_name)
                elif kind == "done":
                    self.last_text = data
                    self.add_history(data)
                    self.set_state("done")
                elif kind == "error":
                    self.set_state("error", data)
        except queue.Empty:
            pass

        t = time.time()
        if self.state == "done" and t >= self.done_until:
            self.set_state("idle")
        if self.state in ("rec", "proc", "done"):
            self.overlay.show()
            self.overlay.draw(self.state, self.engine.level, t, self.last_text)
        else:
            self.overlay.hide()
        if self.root.winfo_viewable():
            self.meter.update_level(self.engine.level, BAD if self.state == "rec" else ACCENT)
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
    App().run()
