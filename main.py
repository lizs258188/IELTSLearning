"""IELTS Vocabulary: python main.py  (add --no-window to run in a browser)."""
import sys
import threading
import time
import urllib.request

from app import audio, config, db, seed, server


def housekeeping():
    while True:
        try:
            db.backup()
        except Exception as e:  # a failed backup must not stop the app
            print("Backup failed:", e)
        time.sleep(3600)


def show_running_instance():
    token = config.load_settings()["api_token"]
    req = urllib.request.Request(f"http://{config.HOST}:{config.PORT}/api/window/show",
                                 method="POST", data=b"", headers={"X-API-Token": token})
    try:
        urllib.request.urlopen(req, timeout=3).close()
    except OSError:
        print(f"Port {config.PORT} is in use by another program.")


def main():
    config.ensure_dirs()
    config.load_settings()
    if server.port_in_use():
        show_running_instance()
        return
    db.init()
    seed.seed_once()
    threading.Thread(target=housekeeping, daemon=True).start()
    audio.downloader.start()
    server.start()
    url = f"http://{config.HOST}:{config.PORT}/"
    if "--no-window" in sys.argv:
        print("Running at", url, "(Ctrl+C to stop)")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    from app import desktop
    desktop.run(url)


if __name__ == "__main__":
    main()
