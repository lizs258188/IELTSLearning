"""Queue building and simplified SM-2 grading."""
import json
import random
from datetime import datetime, timedelta

from . import db

AGAIN, HARD, GOOD = 1, 2, 3
SESSION_SIZE, NEW_LIMIT, MAX_INTERVAL = 40, 10, 365
STATE_FIELDS = ("status", "proficiency", "wrong_count", "interval_days",
                "next_review", "last_seen", "priority")


def end_of_today():
    local = datetime.now().astimezone()
    return db.iso(local.replace(hour=23, minute=59, second=59, microsecond=0))


def next_interval(current, grade):
    if grade == AGAIN:
        return 1.0
    if current < 1:
        return 1.0
    if grade == HARD:
        return min(MAX_INTERVAL, round(current * 1.2, 2))
    if current < 3:
        return 3.0
    if current < 7:
        return 7.0
    return min(MAX_INTERVAL, round(current * 2.5, 2))


def _state(row):
    return {k: row[k] for k in STATE_FIELDS}


def grade_word(word_id, grade, relearn=False):
    """relearn=True marks a repeat within the same session: no interval growth."""
    if grade not in (AGAIN, HARD, GOOD):
        raise ValueError("grade must be 1, 2 or 3")
    now = db.now()
    with db.connect(write=True) as c:
        row = c.execute("SELECT * FROM words WHERE id=?", (word_id,)).fetchone()
        if row is None:
            raise KeyError("word not found")
        early = bool(row["status"] == "learning" and row["next_review"]
                     and row["next_review"] > end_of_today())
        interval, due = row["interval_days"], row["next_review"]
        # A passed card that is not yet due (or a same-session repeat) keeps its schedule.
        if grade == AGAIN or not (relearn or early) or row["status"] == "new":
            interval = next_interval(row["interval_days"], grade)
            due = db.iso(now + timedelta(days=interval))
        proficiency = row["proficiency"]
        if grade == AGAIN:
            proficiency = 0
        elif grade == GOOD and not (relearn or early):
            proficiency += 1
        cur = c.execute("INSERT INTO reviews(word_id,ts,grade,prev) VALUES(?,?,?,?)",
                        (word_id, db.iso(now), grade, json.dumps(_state(row))))
        c.execute("UPDATE words SET status='learning', proficiency=?, wrong_count=?, "
                  "interval_days=?, next_review=?, last_seen=?, priority=0 WHERE id=?",
                  (proficiency, row["wrong_count"] + (grade == AGAIN), interval, due,
                   db.iso(now), word_id))
        return cur.lastrowid


def master_word(word_id):
    with db.connect(write=True) as c:
        row = c.execute("SELECT * FROM words WHERE id=?", (word_id,)).fetchone()
        if row is None:
            raise KeyError("word not found")
        cur = c.execute("INSERT INTO reviews(word_id,ts,grade,prev) VALUES(?,?,?,?)",
                        (word_id, db.iso(db.now()), 0, json.dumps(_state(row))))
        c.execute("UPDATE words SET status='mastered', priority=0, last_seen=? WHERE id=?",
                  (db.iso(db.now()), word_id))
        return cur.lastrowid


def undo(review_id):
    with db.connect(write=True) as c:
        r = c.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
        if r is None:
            raise KeyError("nothing to undo")
        later = c.execute("SELECT 1 FROM reviews WHERE word_id=? AND id>?",
                          (r["word_id"], review_id)).fetchone()
        if later:
            raise ValueError("this word has been graded again since")
        prev = json.loads(r["prev"])
        sets = ", ".join(f"{k}=?" for k in STATE_FIELDS)
        c.execute(f"UPDATE words SET {sets} WHERE id=?",
                  [prev[k] for k in STATE_FIELDS] + [r["word_id"]])
        c.execute("DELETE FROM reviews WHERE id=?", (review_id,))
        return r["word_id"]


def _select(c, where, params, order, limit):
    sql = f"SELECT * FROM words WHERE en_definition<>'' AND {where} ORDER BY {order} LIMIT ?"
    return [db.row_to_word(r) for r in c.execute(sql, [*params, limit])]


def interleave(new, review):
    """One new card, then three reviews."""
    out, n, r = [], list(new), list(review)
    while n or r:
        if n:
            out.append(n.pop(0))
        out.extend(r[:3])
        del r[:3]
    return out


def build_session(mode, source="", fav_load="all"):
    scope, params = "1=1", []
    if source:
        scope, params = "(source_tag=? OR json_extract(clues,'$.topic_cluster')=?)", [source, source]
    new_order = "priority DESC, id"
    due_order = "priority DESC, next_review"
    low = "status='learning' AND wrong_count<=1 AND interval_days>=3"
    missed = "id IN (SELECT word_id FROM reviews WHERE grade=1 AND ts>=?)"
    cutoff = db.iso(db.now() - timedelta(hours=48))

    with db.connect() as c:
        def pick(extra, args, order, limit):
            return _select(c, f"{extra} AND {scope}", [*args, *params], order, limit)

        def high(fav):
            first = pick(f"{fav} status='learning' AND (wrong_count>=2 OR {missed})",
                         [cutoff], "wrong_count DESC, last_seen DESC", SESSION_SIZE)
            seen = {w["id"] for w in first}
            rest = pick(f"{fav} status='learning' AND next_review<=?",
                        [end_of_today()], due_order, SESSION_SIZE)
            return (first + [w for w in rest if w["id"] not in seen])[:SESSION_SIZE]

        if mode == "new_first":
            cards = pick("status='new'", [], new_order, SESSION_SIZE)
        elif mode == "review_low":
            cards = pick(low, [], due_order, SESSION_SIZE)
        elif mode == "review_high":
            cards = high("")
        elif mode == "favorites":
            fav = "is_starred=1 AND"
            if fav_load == "low":
                cards = pick(f"{fav} {low}", [], due_order, SESSION_SIZE)
            elif fav_load == "high":
                cards = high(fav)
            else:
                cards = pick(f"{fav} status<>'mastered'", [],
                             "priority DESC, status='new', next_review, id", SESSION_SIZE)
        elif mode == "deck":  # one passage, all unmastered words
            cards = pick("status<>'mastered'", [], "status<>'new', next_review, id", 200)
        else:
            new = pick("status='new'", [], new_order, NEW_LIMIT)
            review = pick("status='learning' AND next_review<=?", [end_of_today()],
                          due_order, SESSION_SIZE - len(new))
            cards = interleave(new, review)
    if mode == "review_low":
        random.shuffle(cards)
    return cards
