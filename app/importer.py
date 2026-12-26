"""Validation, preview and smart upsert for JSON imports."""
import json
import re

from . import db

WORD_RE = re.compile(r"^[a-z][a-z' \-]{0,78}[a-z']?$")
BACKUP_TYPE = "ielts_vocab_backup"
MAX_WORDS = 10000


def normalise(word):
    return " ".join(str(word).replace("\u2019", "'").lower().split())


def _text(v, limit=2000):
    return v.strip()[:limit] if isinstance(v, str) else ""


def _strings(v):
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list):
        return []
    return [t for t in (_text(x) for x in v) if t]


def _synonyms(v):
    out = []
    for item in (v if isinstance(v, list) else [v] if isinstance(v, str) else []):
        if isinstance(item, dict):
            word, note = _text(item.get("word"), 80), _text(item.get("note"), 200)
        else:
            word, note = _text(item, 80), ""
        if word:
            out.append({"word": word, "note": note})
    return out


def clean(item):
    if not isinstance(item, dict):
        raise ValueError("each entry must be an object")
    word = normalise(item.get("word", ""))
    if not WORD_RE.match(word):
        raise ValueError(f"invalid word: {str(item.get('word'))[:40]!r}")
    clues = item.get("clues") if isinstance(item.get("clues"), dict) else {}
    examples = _strings(item.get("examples")) + _strings(item.get("example"))
    return {
        "word": word,
        "phonetic": _text(item.get("phonetic"), 100),
        "en_definition": _text(item.get("en_definition")),
        "synonyms": _synonyms(item.get("synonyms")),
        "zh_definition": _text(item.get("zh_definition")),
        "examples": list(dict.fromkeys(examples)),
        "clues": {
            "root_hint": _text(clues.get("root_hint"), 500),
            "confusable": _strings(clues.get("confusable")),
            "topic_cluster": _text(clues.get("topic_cluster"), 100),
        },
        "source_tag": _text(item.get("source_tag"), 100),
        "tags": _strings(item.get("tags")),
    }


def parse(payload):
    """Accept a dict, a list, or pasted text (with or without ``` fences)."""
    if isinstance(payload, str):
        text = re.sub(r"^\s*```[a-zA-Z]*\s*|\s*```\s*$", "", payload.strip())
        try:
            payload = json.loads(text)
        except ValueError as e:
            raise ValueError(f"not valid JSON: {e}") from None
    if isinstance(payload, list):
        payload = {"words": payload}
    if not isinstance(payload, dict) or not isinstance(payload.get("words"), list):
        raise ValueError('expected {"source_tag": "...", "words": [...]}')
    if len(payload["words"]) > MAX_WORDS:
        raise ValueError("too many words in one request")
    return payload


def _restore_fields(raw):
    """Scheduling fields from a full backup, applied to newly inserted words only."""
    out = {}
    if raw.get("status") in ("new", "learning", "mastered"):
        out["status"] = raw["status"]
    for k in ("is_starred", "proficiency", "wrong_count", "priority", "interval_days"):
        if isinstance(raw.get(k), (int, float)):
            out[k] = raw[k]
    for k in ("next_review", "last_seen"):
        if isinstance(raw.get(k), str):
            out[k] = raw[k][:40]
    return out


def run(payload, apply=True):
    payload = parse(payload)
    default_source = _text(payload.get("source_tag"), 100)
    is_backup = payload.get("type") == BACKUP_TYPE
    result = {"new": [], "append": [], "skipped_mastered": [], "unchanged": [], "errors": []}
    pending = {}  # keeps the preview right when one batch repeats a word

    with db.connect(write=apply) as c:
        for raw in payload["words"]:
            try:
                item = clean(raw)
            except ValueError as e:
                result["errors"].append(str(e))
                continue
            word = item["word"]
            item["source_tag"] = item["source_tag"] or default_source
            row = c.execute("SELECT * FROM words WHERE word=?", (word,)).fetchone()
            old = db.row_to_word(row) if row else pending.get(word)

            if old is None:
                if not item["en_definition"]:
                    result["errors"].append(f"{word}: en_definition is required for a new word")
                    continue
                result["new"].append(word)
                pending[word] = item
                if apply:
                    values = {k: db.dumps(v) if k in db.JSON_FIELDS else v for k, v in item.items()}
                    if is_backup:
                        values.update(_restore_fields(raw))
                    cols = ",".join(values)
                    marks = ",".join("?" * len(values))
                    c.execute(f"INSERT INTO words({cols}) VALUES({marks})", list(values.values()))
                continue

            if old.get("status") == "mastered":
                result["skipped_mastered"].append(word)
                continue

            changes = {}
            added = [e for e in item["examples"] if e not in old["examples"]]
            if added:
                changes["examples"] = old["examples"] + added
            # Fill blanks (e.g. a stub added from quick lookup); never overwrite.
            for k in ("phonetic", "en_definition", "zh_definition", "synonyms", "source_tag"):
                if item[k] and not old.get(k):
                    changes[k] = item[k]
            clues = dict(old.get("clues") or {})
            for k, v in item["clues"].items():
                if v and not clues.get(k):
                    clues[k] = v
            if clues != (old.get("clues") or {}):
                changes["clues"] = clues

            if not changes:
                result["unchanged"].append(word)
                continue
            result["append"].append(word)
            if word in pending:
                pending[word].update(changes)
            if apply and row:
                sets = ",".join(f"{k}=?" for k in changes)
                vals = [db.dumps(v) if k in db.JSON_FIELDS else v for k, v in changes.items()]
                c.execute(f"UPDATE words SET {sets} WHERE id=?", vals + [row["id"]])
            elif apply:
                sets = ",".join(f"{k}=?" for k in changes)
                vals = [db.dumps(v) if k in db.JSON_FIELDS else v for k, v in changes.items()]
                c.execute(f"UPDATE words SET {sets} WHERE word=?", vals + [word])
    return result


PROMPT = """You are extracting IELTS vocabulary from the reading passage I provide.
Return ONLY valid JSON, with no commentary, in this shape:
{"source_tag": "C18-T1-P2", "words": [{
  "word": "base form, lowercase (phrases such as 'account for' are allowed)",
  "phonetic": "UK IPA",
  "en_definition": "an original full-sentence learner-dictionary definition; wrap 1-3 key paraphrase terms in **double asterisks**",
  "synonyms": [{"word": "...", "note": "nuance"}],
  "zh_definition": "concise Simplified Chinese gloss",
  "examples": ["the sentence from the passage that uses the word"],
  "clues": {"root_hint": "root/affix -> related words", "confusable": ["look-alike"], "topic_cluster": "theme"}
}]}
Write your own definitions; do not copy from any dictionary. Give 2-4 synonyms per word.
Choose words worth learning for IELTS band 6.5-8. Replace the example source_tag with one for this passage.
Do NOT include any of these words, which I have already mastered:
"""


def extraction_prompt():
    with db.connect() as c:
        mastered = [r[0] for r in c.execute("SELECT word FROM words WHERE status='mastered' ORDER BY word")]
    return PROMPT + (", ".join(mastered) if mastered else "(none yet)")
