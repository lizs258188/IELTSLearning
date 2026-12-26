"""UK audio: background download cache plus an offline pyttsx3 fallback."""
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

if __package__:  # not needed by the TTS subprocess
    from . import config, db

YOUDAO = "https://dict.youdao.com/dictvoice?audio={}&type=1"
RESERVED = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(10)}
WORKERS, MIN_GAP, OFFLINE_PAUSE = 5, 0.25, 300


def file_stem(word):
    stem = re.sub(r"[^a-z' \-]", "", word.lower()).strip() or "_"
    return "_" + stem if stem in RESERVED else stem


def mp3_path(word):
    return config.AUDIO_DIR / f"{file_stem(word)}.mp3"


def looks_like_mp3(data):
    return len(data) > 500 and (data[:3] == b"ID3" or (data[0] == 0xFF and data[1] & 0xE0 == 0xE0))


def fetch(word):
    req = urllib.request.Request(YOUDAO.format(urllib.parse.quote(word)),
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as res:
        return res.read(2_000_000)


class Downloader:
    def __init__(self, fetcher=fetch):
        self.fetch = fetcher
        self.queue = queue.Queue()
        self.queued = set()
        self.lock = threading.Lock()
        self.next_slot = 0.0
        self.offline_until = 0.0

    def start(self):
        for _ in range(WORKERS):
            threading.Thread(target=self._work, daemon=True).start()
        threading.Thread(target=self._rescan, daemon=True).start()

    def _rescan(self):
        while True:
            self.scan()
            time.sleep(OFFLINE_PAUSE)

    def scan(self):
        with db.connect() as c:
            words = [r[0] for r in c.execute("SELECT word FROM words")]
        self.add(words)

    def add(self, words):
        with self.lock:
            for w in words:
                if w not in self.queued and not mp3_path(w).exists():
                    self.queued.add(w)
                    self.queue.put(w)

    def _wait_turn(self):
        with self.lock:
            now = time.monotonic()
            slot = max(now, self.next_slot)
            self.next_slot = slot + MIN_GAP
        time.sleep(slot - now)

    def download(self, word):
        if time.monotonic() < self.offline_until:
            return False
        self._wait_turn()
        try:
            data = self.fetch(word)
        except urllib.error.HTTPError:
            return False
        except (urllib.error.URLError, OSError):
            self.offline_until = time.monotonic() + 60
            return False
        if not looks_like_mp3(data):
            return False
        path = mp3_path(word)
        tmp = path.with_name(f"{path.stem}.{threading.get_ident()}.part")
        tmp.write_bytes(data)
        tmp.replace(path)
        return True

    def _work(self):
        while True:
            word = self.queue.get()
            try:
                self.download(word)
            except OSError:
                pass
            finally:
                with self.lock:
                    self.queued.discard(word)

    def status(self):
        with db.connect() as c:
            words = [r[0] for r in c.execute("SELECT word FROM words")]
        cached = sum(mp3_path(w).exists() for w in words)
        return {"cached": cached, "total": len(words),
                "offline": time.monotonic() < self.offline_until, "voice": tts_voice}


downloader = Downloader()
tts_voice = ""
_tts_lock = threading.Lock()


def tts(word):
    """Synthesise a WAV offline. Returns its path, or None if TTS is unavailable."""
    global tts_voice
    path = config.AUDIO_DIR / "_tts" / f"{file_stem(word)}.wav"
    with _tts_lock:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            # A separate process avoids pyttsx3/COM threading hangs in the server.
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                out = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), word, str(path)],
                    capture_output=True, timeout=20, check=True, creationflags=flags)
            except (subprocess.SubprocessError, OSError):
                path.unlink(missing_ok=True)
                return None
            tts_voice = out.stdout.decode("utf-8", "replace").strip()
    return path if path.exists() and path.stat().st_size > 44 else None


def pick_voice(voices):
    def describe(v):
        langs = " ".join(str(x) for x in (getattr(v, "languages", None) or []))
        return f"{v.name} {v.id} {langs}".lower().replace("_", "-")
    for keys in (("hazel",), ("en-gb", "great britain", "united kingdom", "george", "susan"),
                 ("en-us", "en-", "english")):
        for v in voices:
            if any(k in describe(v) for k in keys):
                return v
    return None


def _synthesise(word, out_path):
    import pyttsx3
    engine = pyttsx3.init()
    voice = pick_voice(engine.getProperty("voices"))
    if voice:
        engine.setProperty("voice", voice.id)
    engine.setProperty("rate", 160)
    engine.save_to_file(word, out_path)
    engine.runAndWait()
    print(voice.name if voice else "system default")


if __name__ == "__main__":
    # Run as a script: drop app/ from the import path, it is not needed here.
    sys.path.pop(0)
    _synthesise(sys.argv[1], sys.argv[2])
