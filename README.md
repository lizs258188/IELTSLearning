# IELTS Vocabulary (Windows 11)

## Start
1. Unzip to a folder you can write to (not `Program Files`).
2. Double-click `setup.bat` (needs internet once).
3. In that folder run `python main.py`.

Python 3.10-3.13 is the safest choice. If installing `pywebview`/`pythonnet` fails on a newer
Python, use 3.12 or 3.13. `python main.py --no-window` runs it in a browser at
http://127.0.0.1:18432/ instead, which helps with troubleshooting.

Press `?` in the app for the guide (English / 中文).

## Check these on your PC
They could not be tested where the app was built.

- [ ] `setup.bat` finishes and `python main.py` opens a window
- [ ] A word plays audio; the "Audio cached" count rises while online
- [ ] Offline, a word with no cached file still speaks (Windows voice)
- [ ] `Esc` hides to the tray; the tray icon reopens it; Quit exits
- [ ] `Ctrl+Alt+Space` opens quick lookup over another app and you can type at once
- [ ] Text looks sharp at your display scaling, and the title bar follows the theme

## Data (all beside main.py)
`ielts_vocab.db`, `audio_uk/`, `backups/` (7 days), `exports/`, `settings.json` (holds the API token).
To update the app, keep these and replace the rest.

## Behaviour worth knowing
- Default hotkey is `Ctrl+Alt+Space`; change it in Settings.
- A word added from quick lookup that is not in your library has no definition yet. It stays
  out of study until an import supplies one.
- A JSON export always restores scheduling data for words that are not already in the database.
- Audio comes from an unofficial Youdao endpoint, which may change or stop working.

## Tests
`python -m unittest discover -s tests`
