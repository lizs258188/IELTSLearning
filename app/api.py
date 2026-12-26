"""Framework-independent request handling, so security rules and routes are testable."""
import json
import mimetypes
import threading
from urllib.parse import unquote

from . import audio, config, db, exporter, importer, scheduler

MAX_BODY = 8 * 1024 * 1024
LOCAL_HOSTS = {f"127.0.0.1:{config.PORT}", f"localhost:{config.PORT}"}
desktop = {}  # window actions registered by desktop.py
events = []
_event_lock = threading.Lock()


def push_event(kind, **data):
    with _event_lock:
        events.append({"id": (events[-1]["id"] + 1) if events else 1, "kind": kind, **data})
        del events[:-50]


def reply(data, status=200):
    return status, {"Content-Type": "application/json; charset=utf-8"}, \
        json.dumps(data, ensure_ascii=False).encode("utf-8")


def _file(path, mime=None, extra=None):
    mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if path.suffix == ".js":
        mime = "text/javascript"  # Windows registry can report the wrong type
    return 200, {"Content-Type": mime, "Cache-Control": "no-cache", **(extra or {})}, path.read_bytes()


def handle(method, path, query, headers, body=b""):
    """headers must have lower-case keys. Returns (status, headers, bytes)."""
    host = headers.get("host", "")
    if host not in LOCAL_HOSTS:  # blocks DNS rebinding
        return reply({"error": "forbidden host"}, 403)
    origin = headers.get("origin")
    if origin and origin not in {f"http://{h}" for h in LOCAL_HOSTS}:
        return reply({"error": "cross-origin requests are not allowed"}, 403)
    if headers.get("sec-fetch-site") == "cross-site":
        return reply({"error": "cross-site requests are not allowed"}, 403)
    if len(body) > MAX_BODY:
        return reply({"error": "request too large"}, 413)
    if method not in ("GET", "HEAD"):
        token = config.load_settings()["api_token"]
        auth = headers.get("authorization", "")
        given = headers.get("x-api-token") or (auth[7:] if auth.startswith("Bearer ") else "")
        if given != token:
            return reply({"error": "missing or wrong X-API-Token (see Settings in the app)"}, 401)
    try:
        data = json.loads(body.decode("utf-8-sig")) if body else {}
        return route(method, path, query, data, headers)
    except KeyError as e:
        return reply({"error": str(e).strip("'\"")}, 404)
    except (ValueError, TypeError) as e:
        return reply({"error": str(e)}, 400)


def route(method, path, q, data, headers):
    if method in ("GET", "HEAD"):
        if not path.startswith("/api/"):
            return static(path)
        if path == "/api/words/known":
            with db.connect() as c:
                return reply({s: [r[0] for r in c.execute(
                    "SELECT word FROM words WHERE status=? ORDER BY word", (s,))]
                    for s in ("mastered", "learning")})
        if path == "/api/session":
            return reply({"cards": scheduler.build_session(
                q.get("mode", "balanced"), q.get("source", ""), q.get("fav_load", "all"))})
        if path == "/api/words/lookup":
            return reply({"word": find(q.get("word", ""))})
        if path == "/api/words/search":
            return reply({"words": search(q.get("q", ""))})
        if path == "/api/words/list":
            return reply({"words": word_list(q.get("kind", ""), q.get("tag", ""))})
        if path == "/api/overview":
            with db.connect() as c:
                sources = [dict(r) for r in c.execute(
                    "SELECT source_tag AS tag, COUNT(*) AS count FROM words "
                    "WHERE source_tag<>'' GROUP BY source_tag ORDER BY source_tag")]
            return reply({"heatmap": db.heatmap(), "sources": sources})
        if path == "/api/audio/status":
            return reply(audio.downloader.status())
        if path.startswith("/api/audio/file/"):
            word = importer.normalise(path.rsplit("/", 1)[1])
            p = audio.mp3_path(word)
            return _file(p, "audio/mpeg") if p.exists() else reply({"error": "not cached"}, 404)
        if path == "/api/tts/uk":
            word = importer.normalise(q.get("word", ""))
            if not importer.WORD_RE.match(word):
                raise ValueError("invalid word")
            p = audio.tts(word)
            return _file(p, "audio/wav") if p else reply({"error": "no offline voice available"}, 503)
        if path == "/api/export":
            name, mime, content = exporter.export(
                q.get("scope", "all"), q.get("format", "md"), q.get("source", ""))
            return 200, {"Content-Type": f"{mime}; charset=utf-8",
                         "Content-Disposition": f'attachment; filename="{name}"'}, content
        if path == "/api/prompt":
            return reply({"prompt": importer.extraction_prompt()})
        if path == "/api/settings":
            return reply(config.load_settings())
        if path == "/api/events":
            since = int(q.get("since", 0))
            with _event_lock:
                return reply({"events": [e for e in events if e["id"] > since],
                              "last": events[-1]["id"] if events else 0})
    elif method == "POST":
        if path == "/api/words/batch_import":
            result = importer.run(data, apply=True)
            audio.downloader.add(result["new"])
            if (result["new"] or result["append"]) and headers.get("x-client") != "gui":
                push_event("import", new=len(result["new"]), updated=len(result["append"]))
            return reply(result)
        if path == "/api/words/preview":
            return reply(importer.run(data.get("text", ""), apply=False))
        if path == "/api/grade":
            return reply({"review_id": scheduler.grade_word(
                int(data["id"]), int(data["grade"]), bool(data.get("relearn")))})
        if path == "/api/master":
            return reply({"review_id": scheduler.master_word(int(data["id"]))})
        if path == "/api/undo":
            return reply({"word_id": scheduler.undo(int(data["review_id"]))})
        if path == "/api/star":
            return reply({"word": star(int(data["id"]), data.get("starred"), data.get("tag"))})
        if path == "/api/queue":
            word = queue_word(data.get("word", ""), bool(data.get("star")))
            audio.downloader.add([word["word"]])
            push_event("queued", word=word["word"])
            return reply({"word": word})
        if path == "/api/export/save":
            name, _, content = exporter.export(
                data.get("scope", "all"), data.get("format", "md"), data.get("source", ""))
            config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            target = config.EXPORT_DIR / name
            target.write_bytes(content)
            return reply({"path": str(target)})
        if path == "/api/settings":
            saved = config.save_settings(data)
            if "settings_changed" in desktop:
                desktop["settings_changed"](saved)
            return reply(saved)
        if path.startswith("/api/window/"):
            action = desktop.get(path.rsplit("/", 1)[1])
            if action:
                action()
            return reply({"ok": bool(action)})
    return reply({"error": "not found"}, 404)


def static(path):
    name = unquote(path).lstrip("/") or "index.html"
    root = config.WEB_DIR.resolve()
    target = (root / name).resolve()
    if root not in target.parents or not target.is_file():
        return reply({"error": "not found"}, 404)
    if target.suffix == ".html":
        # Other origins cannot read this page, so only our own UI learns the token.
        html = target.read_text(encoding="utf-8").replace(
            "__API_TOKEN__", config.load_settings()["api_token"])
        return 200, {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store",
                     "X-Frame-Options": "DENY"}, html.encode("utf-8")
    return _file(target)


def find(word):
    with db.connect() as c:
        row = c.execute("SELECT * FROM words WHERE word=?", (importer.normalise(word),)).fetchone()
    return db.row_to_word(row) if row else None


def search(text):
    text = importer.normalise(text)[:80]
    if not text:
        return []
    like = text.replace("\\", "").replace("%", "").replace("_", "")
    with db.connect() as c:
        rows = c.execute(
            "SELECT * FROM words WHERE word LIKE ? OR zh_definition LIKE ? "
            "ORDER BY word<>?, word NOT LIKE ?, word LIMIT 8",
            (f"%{like}%", f"%{like}%", text, f"{like}%"))
        return [db.row_to_word(r) for r in rows]


def word_list(kind, tag):
    where = {"favorites": ("is_starred=1", []),
             "stubborn": ("wrong_count>=2 AND status<>'mastered'", []),
             "cluster": ("source_tag=? OR json_extract(clues,'$.topic_cluster')=?", [tag, tag])}
    if kind not in where:
        raise ValueError("unknown list")
    sql, params = where[kind]
    with db.connect() as c:
        return [dict(r) for r in c.execute(
            f"SELECT id, word, status, wrong_count FROM words WHERE {sql} "
            "ORDER BY wrong_count DESC, word LIMIT 300", params)]


def star(word_id, starred, tag):
    with db.connect(write=True) as c:
        row = c.execute("SELECT * FROM words WHERE id=?", (word_id,)).fetchone()
        if row is None:
            raise KeyError("word not found")
        word = db.row_to_word(row)
        if starred is not None:
            word["is_starred"] = int(bool(starred))
        if isinstance(tag, str) and tag.startswith("#") and len(tag) <= 30:
            tags = word["tags"]
            word["tags"] = [t for t in tags if t != tag] if tag in tags else tags + [tag]
        c.execute("UPDATE words SET is_starred=?, tags=? WHERE id=?",
                  (word["is_starred"], db.dumps(word["tags"]), word_id))
    return word


def queue_word(text, starred):
    """Quick lookup: move a word to the front of the queue, adding a stub if unknown."""
    word = importer.normalise(text)
    if not importer.WORD_RE.match(word):
        raise ValueError("type an English word or phrase")
    with db.connect(write=True) as c:
        row = c.execute("SELECT * FROM words WHERE word=?", (word,)).fetchone()
        if row is None:
            c.execute("INSERT INTO words(word, source_tag, priority, is_starred) VALUES(?,?,1,?)",
                      (word, "Quick lookup", int(starred)))
        elif starred:
            c.execute("UPDATE words SET is_starred=1 WHERE word=?", (word,))
        elif row["status"] == "mastered":
            c.execute("UPDATE words SET status='learning', priority=1, next_review=? WHERE word=?",
                      (db.iso(db.now()), word))
        else:
            c.execute("UPDATE words SET priority=1, next_review=CASE WHEN status='learning' "
                      "THEN ? ELSE next_review END WHERE word=?", (db.iso(db.now()), word))
    return find(word)
