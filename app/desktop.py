"""Windows 11 shell: pywebview windows, tray icon and global hotkey."""
import ctypes
import os
import sys
import threading

from . import api, config

TITLE, SPOT_TITLE = "IELTS Vocabulary", "IELTS Quick Lookup"
WINDOWS = sys.platform == "win32"
MODS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}


def parse_hotkey(text):
    """'ctrl+alt+space' -> (modifiers, virtual key)."""
    mods, key = 0, None
    for part in text.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif part == "space":
            key = 0x20
        elif len(part) == 1 and part.isascii() and part.isalnum():
            key = ord(part.upper())
        elif part[:1] == "f" and part[1:].isdigit() and 1 <= int(part[1:]) <= 12:
            key = 0x6F + int(part[1:])
        else:
            raise ValueError(f"unknown key: {part}")
    if not mods or key is None:
        raise ValueError("use at least one modifier plus a key, e.g. ctrl+alt+space")
    return mods, key


class Hotkey:
    """RegisterHotKey must be called on the thread that pumps its messages."""

    def __init__(self, callback):
        self.callback, self.thread_id, self.thread, self.text = callback, None, None, None

    def set(self, text):
        if not WINDOWS or text == self.text:
            return
        try:
            mods, key = parse_hotkey(text)
        except ValueError as e:
            api.push_event("error", message=f"Hotkey not set: {e}")
            return
        self.stop()
        self.text = text
        ready = threading.Event()
        self.thread = threading.Thread(target=self._loop, args=(mods, key, ready), daemon=True)
        self.thread.start()
        ready.wait(2)

    def stop(self):
        if self.thread:
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)  # WM_QUIT
            self.thread.join(2)
            self.thread = None

    def _loop(self, mods, key, ready):
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # create the queue
        ok = user32.RegisterHotKey(None, 1, mods | 0x4000, key)  # MOD_NOREPEAT
        ready.set()
        if not ok:
            api.push_event("error", message=f"Hotkey {self.text} is used by another app. "
                                            "Choose a different one in Settings.")
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                self.callback()
        if ok:
            user32.UnregisterHotKey(None, 1)


def _hwnd(title):
    return ctypes.windll.user32.FindWindowW(None, title) if WINDOWS else 0


def focus(title):
    hwnd = _hwnd(title)
    if hwnd:
        ctypes.windll.user32.SetForegroundWindow(hwnd)


def style_titlebar(theme):
    hwnd = _hwnd(TITLE)
    if hwnd:
        dark = ctypes.c_int(theme == "dark")
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), 4)


def _icon_image():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, 62, 62), radius=18, fill=(168, 199, 250, 255))
    d.line((17, 18, 32, 48, 47, 18), fill=(19, 19, 20, 255), width=8, joint="curve")
    return img


def run(url):
    if WINDOWS:
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except (AttributeError, OSError):
            pass
        os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
                              "--autoplay-policy=no-user-gesture-required")
    import pystray
    import webview

    theme = config.load_settings()["theme"]
    bg = "#131314" if theme == "dark" else "#F8FAFD"
    main = webview.create_window(TITLE, url, width=1180, height=800,
                                 min_size=(720, 560), background_color=bg)
    spot = webview.create_window(SPOT_TITLE, url + "spotlight.html", width=680, height=440,
                                 frameless=True, on_top=True, hidden=True, background_color=bg)
    state = {"quitting": False}

    def show_main():
        main.show()
        main.restore()
        focus(TITLE)

    def show_spot():
        screen = webview.screens[0]
        spot.move(max(0, (screen.width - 680) // 2), max(0, screen.height // 5))
        spot.show()
        focus(SPOT_TITLE)
        spot.evaluate_js("window.openSpotlight && window.openSpotlight()")

    def hide_on_close(window):
        def handler():
            if state["quitting"]:
                return True
            # Hiding from inside the closing event can deadlock WinForms.
            threading.Thread(target=window.hide, daemon=True).start()
            return False
        return handler

    main.events.closing += hide_on_close(main)
    spot.events.closing += hide_on_close(spot)

    hotkey = Hotkey(show_spot)

    def settings_changed(settings):
        hotkey.set(settings["hotkey"])
        style_titlebar(settings["theme"])

    api.desktop.update(hide=main.hide, show=show_main, hide_spotlight=spot.hide,
                       settings_changed=settings_changed)

    def quit_app(icon, _item):
        state["quitting"] = True
        hotkey.stop()
        icon.stop()
        spot.destroy()
        main.destroy()

    tray = pystray.Icon("ielts_vocab", _icon_image(), TITLE, menu=pystray.Menu(
        pystray.MenuItem("Open / 打开", lambda i, m: show_main(), default=True),
        pystray.MenuItem("Quick lookup / 快速查词", lambda i, m: show_spot()),
        pystray.MenuItem("Quit / 退出", quit_app)))

    def on_start():
        tray.run_detached()
        settings = config.load_settings()
        hotkey.set(settings["hotkey"])
        style_titlebar(settings["theme"])

    webview.start(on_start, gui="edgechromium" if WINDOWS else None)
