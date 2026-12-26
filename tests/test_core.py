"""python -m unittest discover -s tests   (standard library only)"""
import json
import os
import shutil
import tempfile
import threading
import unittest
from datetime import date, timedelta

TMP = tempfile.mkdtemp()
os.environ["IELTS_HOME"] = TMP

from app import api, audio, config, db, desktop, exporter, importer, scheduler, seed  # noqa: E402


def call(method, url, data=None, token=True, **headers):
    path, _, qs = url.partition("?")
    query = dict(p.split("=", 1) for p in qs.split("&") if p)
    h = {"host": "127.0.0.1:18432", **headers}
    if token:
        h["x-api-token"] = config.load_settings()["api_token"]
    body = json.dumps(data).encode() if data is not None else b""
    status, _, out = api.handle(method, path, query, h, body)
    try:
        return status, json.loads(out)
    except ValueError:
        return status, out


def entry(word, **extra):
    return {"word": word, "en_definition": f"A definition of {word}.", **extra}


class Base(unittest.TestCase):
    def setUp(self):
        for f in (config.DB_PATH, config.DB_PATH.with_name("ielts_vocab.db-wal"),
                  config.DB_PATH.with_name("ielts_vocab.db-shm")):
            f.unlink(missing_ok=True)
        db.init()
        seed.seed_once()

    def word(self, name="mitigate"):
        return api.find(name)


class SchedulerTests(Base):
    def test_seed_and_session_caps(self):
        self.assertEqual(len(seed.SEED), 15)
        self.assertEqual(len(scheduler.build_session("balanced")), 10)
        self.assertEqual(len(scheduler.build_session("new_first")), 15)
        seed.seed_once()
        self.assertEqual(len(scheduler.build_session("new_first")), 15)

    def test_interval_ladder(self):
        value, seen = 0, []
        for _ in range(5):
            value = scheduler.next_interval(value, scheduler.GOOD)
            seen.append(value)
        self.assertEqual(seen, [1, 3, 7, 17.5, 43.75])
        self.assertEqual(scheduler.next_interval(10, scheduler.HARD), 12)
        self.assertEqual(scheduler.next_interval(10, scheduler.AGAIN), 1)

    def test_relearn_and_early_do_not_grow(self):
        i = self.word()["id"]
        scheduler.grade_word(i, 1)
        scheduler.grade_word(i, 3, relearn=True)
        self.assertEqual(self.word()["interval_days"], 1)
        self.assertEqual(self.word()["wrong_count"], 1)
        scheduler.grade_word(i, 3)  # due tomorrow, so this is early
        self.assertEqual(self.word()["interval_days"], 1)

    def test_undo_restores_exact_state(self):
        before = self.word()
        a = scheduler.grade_word(before["id"], 1)
        b = scheduler.master_word(before["id"])
        with self.assertRaises(ValueError):
            scheduler.undo(a)
        scheduler.undo(b)
        scheduler.undo(a)
        self.assertEqual(self.word(), before)

    def test_review_modes(self):
        i = self.word()["id"]
        scheduler.grade_word(i, 1)
        self.assertEqual([w["word"] for w in scheduler.build_session("review_high")], ["mitigate"])
        self.assertEqual(scheduler.build_session("review_low"), [])
        with db.connect(write=True) as c:
            c.execute("UPDATE words SET wrong_count=0, interval_days=5 WHERE id=?", (i,))
        self.assertEqual(len(scheduler.build_session("review_low")), 1)

    def test_filters(self):
        api.star(self.word()["id"], True, "#Writing")
        for load in ("all",):
            self.assertEqual(len(scheduler.build_session("favorites", fav_load=load)), 1)
        self.assertTrue(scheduler.build_session("deck", "Environment"))
        self.assertEqual(scheduler.build_session("balanced", "nope"), [])

    def test_interleave(self):
        self.assertEqual(scheduler.interleave(["N", "M"], list("abcdefg")), list("NabcMdefg"))


class ImportTests(Base):
    def test_upsert_rules(self):
        scheduler.master_word(self.word("ubiquitous")["id"])
        payload = {"source_tag": "C18", "words": [
            entry("Mitigate", example="A new sentence.", en_definition="Other."),
            entry("ubiquitous"), entry("account  for"), entry("<script>"),
            entry("account for", examples=["Second."])]}
        original = self.word()["en_definition"]
        preview = importer.run(payload, apply=False)
        self.assertIsNone(api.find("account for"))
        result = importer.run(payload)
        self.assertEqual(preview, result)
        self.assertEqual(result["new"], ["account for"])
        self.assertEqual(result["skipped_mastered"], ["ubiquitous"])
        self.assertEqual(result["append"], ["mitigate", "account for"])
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(self.word()["en_definition"], original)
        self.assertIn("A new sentence.", self.word()["examples"])
        self.assertIn("ubiquitous", importer.extraction_prompt().split("mastered:")[1])

    def test_fenced_text(self):
        text = "```json\n" + json.dumps({"words": [entry("resilient")]}) + "\n```"
        self.assertEqual(importer.run(text)["new"], ["resilient"])

    def test_stub_is_hidden_until_filled(self):
        api.queue_word("resilient", False)
        self.assertNotIn("resilient", [w["word"] for w in scheduler.build_session("new_first")])
        importer.run({"words": [entry("resilient")]})
        self.assertEqual(scheduler.build_session("new_first")[0]["word"], "resilient")

    def test_backup_round_trip(self):
        scheduler.grade_word(self.word()["id"], 1)
        _, _, content = exporter.export("all", "json")
        before = self.word()
        with db.connect(write=True) as c:
            c.execute("DELETE FROM words")
        importer.run(content.decode())
        after = self.word()
        before.pop("id"), after.pop("id")
        self.assertEqual(before, after)

    def test_exports(self):
        api.star(self.word()["id"], True, None)
        self.assertIn(b"## mitigate", exporter.export("favorites", "md")[2])
        csv_bytes = exporter.export("source", "csv", "Starter-Academic")[2]
        self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(exporter._safe_cell("=1+1"), "'=1+1")


class ApiTests(Base):
    def test_security(self):
        self.assertEqual(call("GET", "/api/words/known", host="evil.example:18432")[0], 403)
        self.assertEqual(call("GET", "/api/words/known", origin="https://evil.example")[0], 403)
        body = {"words": [entry("resilient")]}
        self.assertEqual(call("POST", "/api/words/batch_import", body, token=False)[0], 401)
        self.assertEqual(call("POST", "/api/words/batch_import", body)[0], 200)
        self.assertEqual(call("GET", "/../app/api.py")[0], 404)
        self.assertEqual(call("GET", "/%2e%2e/main.py")[0], 404)
        page = call("GET", "/", token=False)[1]
        self.assertIn(config.load_settings()["api_token"].encode(), page)

    def test_every_web_file_is_served(self):
        for f in config.WEB_DIR.rglob("*"):
            if f.is_file():
                url = "/" + f.relative_to(config.WEB_DIR).as_posix()
                self.assertEqual(call("GET", url)[0], 200, url)

    def test_bad_requests(self):
        self.assertEqual(call("POST", "/api/grade", {"id": 1, "grade": 9})[0], 400)
        self.assertEqual(call("POST", "/api/grade", {"id": 999, "grade": 3})[0], 404)
        self.assertEqual(call("POST", "/api/words/batch_import", {"nope": 1})[0], 400)
        self.assertEqual(call("GET", "/api/words/known")[1], {"mastered": [], "learning": []})

    def test_concurrent_writes(self):
        errors = []

        def work(n):
            try:
                importer.run({"words": [entry(f"term {chr(97 + n)}{chr(97 + i)}") for i in range(20)]})
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])


class OtherTests(Base):
    def test_backups_keep_seven(self):
        shutil.rmtree(config.BACKUP_DIR, ignore_errors=True)
        for i in range(10):
            db.backup(date(2026, 1, 1) + timedelta(days=i))
        names = sorted(p.name for p in config.BACKUP_DIR.iterdir())
        self.assertEqual(len(names), 7)
        self.assertTrue(names[0].endswith("01-04.db"))

    def test_audio_download(self):
        config.ensure_dirs()
        d = audio.Downloader(lambda w: b"ID3" + bytes(1000))
        self.assertTrue(d.download("con"))
        self.assertEqual(audio.mp3_path("con").name, "_con.mp3")
        d.fetch = lambda w: b"<html>error</html>"
        self.assertFalse(d.download("other"))
        self.assertFalse(audio.mp3_path("other").exists())

    def test_hotkey_parsing(self):
        self.assertEqual(desktop.parse_hotkey("Ctrl+Alt+Space"), (3, 0x20))
        self.assertEqual(desktop.parse_hotkey("alt+space"), (1, 0x20))
        with self.assertRaises(ValueError):
            desktop.parse_hotkey("space")


if __name__ == "__main__":
    unittest.main()
