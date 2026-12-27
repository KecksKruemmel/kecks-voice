import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for name in ("keyboard", "pyperclip", "sounddevice", "faster_whisper"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["faster_whisper"].WhisperModel = object

import kecksvoice as kv

kv.beep = lambda *a: None


class Clipboard:
    def __init__(self, text="", formats=0, locked=False):
        self.text, self.formats, self.locked = text, formats, locked

    def paste(self):
        if self.locked:
            raise RuntimeError("gesperrt")
        return self.text

    def copy(self, text):
        self.text, self.formats = text, 1 if text else 0


class PasteTests(unittest.TestCase):
    def run_paste(self, board, during=None):
        sent, typed = [], []

        def send(keys):
            sent.append(board.text)
            if during:
                during()

        user32 = SimpleNamespace(CountClipboardFormats=lambda: board.formats)
        with mock.patch.object(kv, "pyperclip", board), \
                mock.patch.object(kv, "keyboard", SimpleNamespace(send=send, write=typed.append)), \
                mock.patch.object(kv.ctypes, "windll", SimpleNamespace(user32=user32), create=True), \
                mock.patch.object(kv.time, "sleep"):
            kv.paste("Hallo\nWelt")
        return sent, typed

    def test_text_is_restored(self):
        board = Clipboard("alt", 1)
        self.assertEqual(self.run_paste(board), (["Hallo\nWelt"], []))
        self.assertEqual(board.text, "alt")

    def test_picture_or_files_stay_untouched(self):
        board = Clipboard("", 3)
        self.assertEqual(self.run_paste(board), ([], ["Hallo Welt"]))
        self.assertEqual((board.text, board.formats), ("", 3))

    def test_locked_clipboard_types_the_text(self):
        self.assertEqual(self.run_paste(Clipboard(locked=True)), ([], ["Hallo Welt"]))

    def test_new_copy_by_the_user_wins(self):
        board = Clipboard("alt", 1)
        self.run_paste(board, lambda: board.copy("neu"))
        self.assertEqual(board.text, "neu")


class FillerTests(unittest.TestCase):
    def test_fillers(self):
        self.assertEqual(kv.clean_rules("ähm er kommt um drei", "de"), "Er kommt um drei")
        self.assertEqual(kv.clean_rules("um I think so", "en"), "I think so")
        self.assertEqual(kv.clean_rules("eu tenho um carro", "pt"), "Eu tenho um carro")
        self.assertEqual(kv.clean_rules("er is er een", "nl"), "Er is er een")


class KeyTests(unittest.TestCase):
    def wanted(self, name, local):
        def key_name(lparam, buffer, size):
            buffer.value = local
            return len(local)

        user32 = SimpleNamespace(GetKeyNameTextW=key_name)
        with mock.patch.object(kv.ctypes, "windll", SimpleNamespace(user32=user32), create=True), \
                mock.patch.object(kv, "keyboard", SimpleNamespace(normalize_name=str.lower)):
            return kv.key_filter(name)

    def test_left_and_right_ctrl_differ(self):
        for local, left in (("Right Ctrl", "ctrl"), ("STRG-RECHTS", "strg")):
            code, wanted = self.wanted("right ctrl", local)
            self.assertEqual(code, 29)
            self.assertTrue(wanted(SimpleNamespace(scan_code=29, name=local.lower())))
            self.assertFalse(wanted(SimpleNamespace(scan_code=29, name=left)))

    def test_right_shift_works_with_a_german_key_name(self):
        code, wanted = self.wanted("right shift", "")
        self.assertEqual(code, "right shift")
        self.assertTrue(wanted(SimpleNamespace(scan_code=54, name="umschalt rechts")))


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.events = kv.queue.Queue()
        self.engine = kv.Engine({"model": "small", "language": "auto", "ollama": False}, self.events)

    def kinds(self):
        return [self.events.get_nowait()[0] for _ in range(self.events.qsize())]

    def test_old_model_stays_until_the_new_one_is_ready(self):
        self.engine.model = "alt"

        def slow(name, **kw):
            self.assertEqual(self.engine.model, "alt")
            return name

        with mock.patch.object(kv, "WhisperModel", slow):
            self.engine.load_model()
        self.assertEqual(self.engine.model, "small")

    def test_late_model_does_not_replace_the_chosen_one(self):
        self.engine.model = "tiny"

        def slow(name, **kw):
            self.engine.cfg["model"] = "tiny"
            return name

        with mock.patch.object(kv, "WhisperModel", slow):
            self.engine.load_model()
        self.assertEqual(self.engine.model, "tiny")
        self.assertNotIn("ready", self.kinds())

    def test_failed_download_keeps_the_old_model(self):
        self.engine.model = "alt"
        with mock.patch.object(kv, "WhisperModel", mock.Mock(side_effect=RuntimeError("offline"))):
            self.engine.load_model()
        self.assertEqual(self.engine.model, "alt")
        self.assertIn("error", self.kinds())

    def test_microphone_comes_back(self):
        plugged = []

        class Stream:
            def __init__(self, **kw):
                if not plugged:
                    raise RuntimeError("kein Gerät")

            def start(self):
                pass

            def close(self):
                pass

        calls = []
        sd = SimpleNamespace(InputStream=Stream, _terminate=lambda: calls.append(1), _initialize=lambda: None,
                             query_devices=lambda kind: {"name": "Headset"})
        self.engine.model = "small"
        with mock.patch.object(kv, "sd", sd), mock.patch.object(kv.time, "monotonic", lambda: clock[0]):
            clock = [100.0]
            self.engine.start()
            self.engine.start()
            self.assertEqual(len(calls), 1, "key repeat does not hammer the audio system")
            self.assertTrue(self.engine.mic_error and not self.engine.recording)
            plugged.append(True)
            clock[0] = 103.0
            self.engine.start()
            self.assertTrue(self.engine.recording and self.engine.mic_error is None)
            self.engine._cb(np.zeros((160, 1), dtype=np.float32), 160, None, None)
            self.engine.stop()
            clock[0] = 110.0
            self.engine.start()
            self.assertEqual(len(calls), 3, "silent stream is opened again")

    def test_dictation_reaches_the_history_before_pasting(self):
        self.engine.model = SimpleNamespace(transcribe=lambda *a, **k: ([SimpleNamespace(text="Hallo")], SimpleNamespace(language="de")))
        jobs = iter([np.zeros(16000)])

        def get():
            try:
                return next(jobs)
            except StopIteration:
                raise SystemExit

        self.engine.jobs = SimpleNamespace(get=get)
        with mock.patch.object(kv, "paste", mock.Mock(side_effect=RuntimeError("gesperrt"))), self.assertRaises(SystemExit):
            self.engine._worker()
        self.assertEqual(self.kinds(), ["done", "error"])


@unittest.skipUnless(sys.platform == "win32", "Windows")
class InstanceTests(unittest.TestCase):
    def test_second_start_wakes_the_first(self):
        with mock.patch.object(kv, "APP_NAME", "KecksVoice.Test"):
            first = kv.claim_instance(True)
            self.assertFalse(first())
            self.assertIsNone(kv.claim_instance(False))
            self.assertFalse(first(), "autostart stays in the tray")
            self.assertIsNone(kv.claim_instance(True))
            self.assertTrue(first())
            self.assertFalse(first())


if __name__ == "__main__":
    unittest.main(verbosity=2)
