"""Markdown / CSV / JSON export."""
import csv
import io
import json
import re
from datetime import datetime

from . import db, importer

SCOPES = {
    "favorites": "is_starred=1",
    "stubborn": "wrong_count>=2 AND status<>'mastered'",
    "source": "source_tag=?",
    "learned": "status IN ('learning','mastered')",
    "all": "1=1",
}
MIME = {"md": "text/markdown", "csv": "text/csv", "json": "application/json"}


def _words(scope, source):
    if scope not in SCOPES:
        raise ValueError("unknown scope")
    params = [source] if scope == "source" else []
    with db.connect() as c:
        rows = c.execute(f"SELECT * FROM words WHERE {SCOPES[scope]} ORDER BY word", params)
        return [db.row_to_word(r) for r in rows]


def _plain(text):
    return (text or "").replace("**", "")


def _safe_cell(v):
    v = str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def export(scope="all", fmt="md", source=""):
    """Returns (filename, mime, bytes)."""
    if fmt not in MIME:
        raise ValueError("format must be md, csv or json")
    # A full backup always covers every word, so a restore is complete.
    words = _words(scope, source)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    label = re.sub(r"[^A-Za-z0-9_-]+", "-", source) if scope == "source" else scope
    name = f"ielts-{label or 'source'}-{stamp}.{fmt}"
    if fmt == "json":
        data = {"type": importer.BACKUP_TYPE, "version": 1, "words": words}
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    elif fmt == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["word", "phonetic", "definition", "synonyms", "chinese", "examples",
                    "source", "status", "wrong_count"])
        for x in words:
            w.writerow([_safe_cell(v) for v in (
                x["word"], x["phonetic"], _plain(x["en_definition"]),
                "; ".join(s["word"] for s in x["synonyms"]), x["zh_definition"],
                " | ".join(x["examples"]), x["source_tag"], x["status"], x["wrong_count"])])
        body = out.getvalue().encode("utf-8-sig")
    else:
        lines = ["<style>@page { size: A4; margin: 16mm; }</style>", "",
                 "# IELTS Vocabulary Study Sheet", "",
                 f"{len(words)} words · {datetime.now():%Y-%m-%d}", ""]
        for x in words:
            lines += [f"## {x['word']}  {x['phonetic']}".rstrip(), "",
                      _plain(x["en_definition"]), ""]
            if x["synonyms"]:
                lines += ["**Synonyms:** " + ", ".join(s["word"] for s in x["synonyms"]), ""]
            if x["zh_definition"]:
                lines += ["**中文:** " + x["zh_definition"], ""]
        body = "\n".join(lines).encode("utf-8")
    return name, MIME[fmt], body
