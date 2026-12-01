"""
Answer memory: answer a repeated question instantly, but only while the old answer is provably current.

A question that was answered once can be answered again with no document
search beyond one quick retrieval and no AI call at all, which saves time and
the free daily allowance. The danger is a stale answer. VNIT often publishes an
extension or a revised notice *as a new document*: the fee deadline moves, the
old notice stays online unchanged, and an answer built on it is now wrong.
Checking only that the documents the old answer used are unchanged would miss
that completely. So a saved answer is reused only when several independent
checks all say it is still current, cheapest first:

  1. the key matches exactly: the stand-alone question (after follow-up
     rewriting, normalised), the student's details it carries, the language;
  2. it is young enough: 3 days for fees, calendar, scholarship, admission and
     placement questions and for any answer that contains a date, 30 otherwise;
  3. every document it used still exists with the same content (a hash of its
     data/raw file);
  4. no newer document on the topic: the first search (the same retrieval the
     answer path uses, no AI) is run for the question, and every document in
     today's top 7 must have been in the saved top 7, and none of them may be
     dated after the answer was given. This is the check that catches an
     extension notice: it shows up among the top results and forces a fresh
     answer.

If any check fails the entry is marked stale (kept for --stats, never reused)
and the normal path runs.

The corpus fingerprint (every data/raw file's name and modification time, and
the search index's) decides whether check 4 needs its search. Unchanged since
the answer was saved: not one document was added or changed, so no newer
document can exist and the search would return exactly what it returned then;
the answer is reused without it (well under a second). Changed: the search is
run and check 4 applies in full, and when it passes the trace says the
documents changed, but none this answer depends on.

Only final answers that can be trusted are saved: written by the agent or the
one-call AI path (not quoted passages, not a fallback), verified or with
nothing to check (never a warning answer), not a refusal or "who can help"
hand-off (new documents may make it answerable), not a clarifying question, a
greeting or a labelled general answer, and not one that used the `today` or
`fetch_vnit_page` tools (those depend on the moment). Measurements never use
the memory: check_answers.py switches it off (ANSWER_CACHE=off).

    python answer_cache.py --stats          entries, hits, stale by reason
    python answer_cache.py --clear          forget everything
    python answer_cache.py --clear-topic fees
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
RAW = DATA / "raw"
DEFAULT_DB = DATA / "processed" / "answer_cache.sqlite"
INDEX_FILES = [DATA / "processed" / name for name in ("index.pkl", "chunks.jsonl", "facts.db")]

DATED_TOPICS = {"fees", "calendar", "scholarship", "admission", "placement"}
SHORT_DAYS = 3
LONG_DAYS = 30
TOP_K = 7
MOMENT_TOOLS = {"today", "fetch_vnit_page"}
REUSABLE_VERDICTS = {"verified", "nothing to check"}

_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
DATE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"                                  # 2026-12-17
    r"|\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b"                    # 17/12/2026
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s*(?:of\s+)?{_MONTHS}\b"   # 17th December
    rf"|\b{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?\b",            # December 17
    re.I)


def _on(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() not in ("off", "0", "false", "no", "")


def fake_llm() -> bool:
    return _on("AGENT_FAKE_LLM", "off")


def enabled() -> bool:
    """ANSWER_CACHE (default on), and only when an AI is set up (a key, or the pretend AI).

    The memory saves AI answers, so with no AI there is nothing to save, and
    quoted-passage mode and the measurement scripts that remove the key
    (evidence_check.py) behave exactly as they did before it existed.
    """
    return _on("ANSWER_CACHE", "on") and (bool(os.environ.get("GENAI_API_KEY")) or fake_llm())


def db_path() -> Path:
    """The pretend AI (AGENT_FAKE_LLM) keeps its own file, so its answers are never reused by the real one."""
    if os.environ.get("ANSWER_CACHE_DB"):
        return Path(os.environ["ANSWER_CACHE_DB"])
    return DEFAULT_DB.with_name("answer_cache_fake_llm.sqlite") if fake_llm() else DEFAULT_DB


def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE IF NOT EXISTS answers (
        id INTEGER PRIMARY KEY, key TEXT, question TEXT, topic TEXT, answered_at TEXT,
        reply TEXT, sources TEXT, top_docs TEXT, fingerprint TEXT,
        hits INTEGER DEFAULT 0, stale_reason TEXT)""")
    con.execute("CREATE INDEX IF NOT EXISTS answers_key ON answers (key, stale_reason)")
    return con


# ------------------------------------------------------------ the key

def normalise(question: str) -> str:
    """Lower case, punctuation and repeated spaces removed, digits and letters (any script) kept."""
    text = re.sub(r"[^\w\s]", " ", (question or "").lower())
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip()


def make_key(question: str, details: dict, lang: str) -> str:
    """The stand-alone question, the student's details it carries, and the answer language."""
    parts = [normalise(question), sorted((details or {}).items()), lang or "en"]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


# ------------------------------------------------------------ the documents

_raw_index = {}
_hashes = {}


def raw_index() -> dict:
    """source URL -> its data/raw file, read once from the files' SOURCE_URL headers."""
    if not _raw_index:
        for path in RAW.glob("*.txt"):
            with path.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if line.startswith("SOURCE_URL:"):
                        _raw_index[line.split(":", 1)[1].strip()] = path
                        break
                    if line.strip() == "---":
                        break
    return _raw_index


def content_hash(url: str):
    """Hash of the document's data/raw file, or None when the document is gone."""
    path = raw_index().get(url)
    if path is None or not path.exists():
        return None
    stat = path.stat()
    known = _hashes.get(path)
    if known and known[0] == (stat.st_mtime_ns, stat.st_size):
        return known[1]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    _hashes[path] = ((stat.st_mtime_ns, stat.st_size), digest)
    return digest


def corpus_fingerprint() -> str:
    """A hash over every data/raw file's name and modification time, and the search index's.

    Worked out on every lookup (about 10 ms for ~530 files), not once at
    startup, so a notice added while the server runs is noticed at once.
    """
    h = hashlib.sha256()
    paths = sorted(RAW.glob("*.txt")) + [p for p in INDEX_FILES if p.exists()]
    for path in paths:
        h.update(f"{path.name}:{path.stat().st_mtime_ns}\n".encode())
    return h.hexdigest()


def corpus_unchanged(entry: dict) -> bool:
    """True when not one document or index file has changed since the entry was saved.

    Then check 4 can't fail for the reason it exists: no newer document can be
    in today's search, and the search would return exactly what it returned
    when the answer was given (same documents, same index, same models). So the
    search (several seconds on a laptop CPU, almost all of it the reranker) is
    only run when something has changed.
    """
    return entry["fingerprint"] == corpus_fingerprint()


def top_documents(report: dict, k: int = TOP_K) -> dict:
    """{source URL: document date} of the first search's top k documents, best first."""
    results = []
    for sq in report.get("sub_questions", []):
        results += sq.get("results", [])
    results += report.get("whole_question_results", [])
    results.sort(key=lambda r: r.get("rerank", r.get("score", 0)), reverse=True)
    docs = {}
    for r in results:
        url = r.get("source_url")
        if url and url not in docs:
            docs[url] = r.get("fetched") or ""
        if len(docs) == k:
            break
    return docs


# ------------------------------------------------------------ what may be saved

def why_not_storable(reply: dict):
    """None when the reply may be saved, otherwise the reason it may not."""
    import verifier  # here, so --stats and --clear don't load the search stack
    mode = str(reply.get("mode", ""))
    if not mode.startswith(("agent", "llm")):
        return "not written by the agent or the one-call AI path"
    if reply.get("clarify"):
        return "a clarifying question"
    verdict = (reply.get("verification") or {}).get("verdict")
    if verdict not in REUSABLE_VERDICTS:
        return f"verification was {verdict!r}"
    if verifier.is_refusal(reply.get("answer", "")):
        return "a refusal"
    trace = reply.get("trace") or []
    if any(t.get("step") == "handoff" for t in trace):
        return "a 'who can help' hand-off"
    if reply.get("task") in ("general", "chat"):
        return "a general or chat answer"
    used = {t.get("tool") for t in trace if t.get("step") == "tool"}
    if used & MOMENT_TOOLS:
        return "it used a tool that depends on the moment"
    return None


def store(key: str, reply: dict, topic, report: dict, now: datetime = None):
    """Save a final answer with what is needed to prove later that it is still current."""
    if why_not_storable(reply):
        return False
    now = now or datetime.now()
    sources = [{"url": s["url"], "hash": content_hash(s["url"]), "date": s.get("date") or ""}
               for s in reply.get("sources", []) if s.get("url")]
    with connect() as con:
        con.execute("UPDATE answers SET stale_reason = 'replaced by a newer answer' "
                    "WHERE key = ? AND stale_reason IS NULL", (key,))
        con.execute("INSERT INTO answers (key, question, topic, answered_at, reply, sources, top_docs, fingerprint) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (key, reply.get("understood_as") or reply.get("question"), topic or "",
                     now.isoformat(timespec="seconds"), json.dumps(reply, ensure_ascii=False),
                     json.dumps(sources), json.dumps(top_documents(report)), corpus_fingerprint()))
    return True


# ------------------------------------------------------------ when it may be reused

def age_limit(topic, answer: str) -> int:
    return SHORT_DAYS if (topic in DATED_TOPICS or DATE.search(answer or "")) else LONG_DAYS


def candidate(key: str, now: datetime = None):
    """Checks 1-3, which need no search. Returns (entry, None) or (None, reason why not)."""
    now = now or datetime.now()
    with connect() as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM answers WHERE key = ? AND stale_reason IS NULL "
                          "ORDER BY id DESC LIMIT 1", (key,)).fetchone()
    if row is None:
        return None, None
    entry = dict(row)
    reply = json.loads(entry["reply"])
    answered = datetime.fromisoformat(entry["answered_at"])
    days = age_limit(entry["topic"], reply.get("answer", ""))
    if now - answered > timedelta(days=days):
        why = "dates and fees" if days == SHORT_DAYS else "other answers"
        return None, _stale(entry["id"], f"older than the {days}-day limit for {why}")
    for source in json.loads(entry["sources"]):
        if content_hash(source["url"]) != source["hash"]:
            return None, _stale(entry["id"], "its source document changed")
    entry["reply"] = reply
    return entry, None


def still_current(entry: dict, report: dict):
    """Check 4, on today's first search: None when it holds, otherwise the reason (and the entry is marked)."""
    saved = json.loads(entry["top_docs"])
    answered_day = entry["answered_at"][:10]
    for url, date in top_documents(report).items():
        if url not in saved or (date and date > answered_day):
            title = _title(report, url)
            return _stale(entry["id"], f"a newer document on this topic appeared — {title}")
    return None


def reuse(entry: dict) -> dict:
    """The saved reply, marked as coming from memory, with the checks that passed."""
    with connect() as con:
        con.execute("UPDATE answers SET hits = hits + 1 WHERE id = ?", (entry["id"],))
    reply = dict(entry["reply"])
    day = entry["answered_at"][:10]
    checks = ["same question, details and language", "within the age limit",
              "source documents unchanged", "no newer document on the topic"]
    intro = [{"step": "memory", "text": (
        f"I answered this same question on {day}. The documents I used then are unchanged and no newer "
        "document on this topic has appeared, so I'm reusing that answer.")}]
    if corpus_unchanged(entry):
        intro.append({"step": "memory", "text": "Not one of VNIT's documents has been added or changed since, "
                                                "so no search was needed to check for newer ones."})
    else:
        intro.append({"step": "memory", "text": "VNIT's documents have changed since then, but none that this "
                                                "answer depends on: a fresh search found no newer document "
                                                "on this topic."})
    intro.append({"step": "memory", "text": "Original steps:"})
    reply["trace"] = intro + list(reply.get("trace") or [])
    reply["mode"] = f"memory (answered on {day})"
    reply["memory"] = {"answered_at": entry["answered_at"], "checks_passed": checks}
    return reply


def _stale(entry_id: int, reason: str) -> str:
    with connect() as con:
        con.execute("UPDATE answers SET stale_reason = ? WHERE id = ?", (reason, entry_id))
    return reason


def _title(report: dict, url: str) -> str:
    results = [r for sq in report.get("sub_questions", []) for r in sq.get("results", [])]
    results += report.get("whole_question_results", [])
    return next((r.get("title") or url for r in results if r.get("source_url") == url), url)


# ------------------------------------------------------------ admin

def stats() -> dict:
    with connect() as con:
        total = con.execute("SELECT COUNT(*), COALESCE(SUM(hits), 0) FROM answers").fetchone()
        live = con.execute("SELECT COUNT(*) FROM answers WHERE stale_reason IS NULL").fetchone()[0]
        stale = con.execute("SELECT stale_reason, COUNT(*) FROM answers WHERE stale_reason IS NOT NULL "
                            "GROUP BY stale_reason ORDER BY 2 DESC").fetchall()
    return {"entries": total[0], "current": live, "hits": total[1],
            "stale": {_reason_kind(r): n for r, n in stale}}


def _reason_kind(reason: str) -> str:
    return reason.split(" — ")[0]


def clear(topic: str = None) -> int:
    with connect() as con:
        if topic:
            return con.execute("DELETE FROM answers WHERE topic = ?", (topic,)).rowcount
        return con.execute("DELETE FROM answers").rowcount


def main():
    ap = argparse.ArgumentParser(description="The chatbot's answer memory.")
    ap.add_argument("--stats", action="store_true", help="entries, hits, and stale entries by reason")
    ap.add_argument("--clear", action="store_true", help="forget every saved answer")
    ap.add_argument("--clear-topic", metavar="TOPIC", help="forget saved answers on one topic (fees, hostel, ...)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.clear:
        print(f"Forgot {clear()} saved answers.")
    elif a.clear_topic:
        print(f"Forgot {clear(a.clear_topic)} saved answers on {a.clear_topic}.")
    else:
        s = stats()
        print(f"{s['entries']} saved answers ({s['current']} current), reused {s['hits']} times.")
        for reason, n in s["stale"].items():
            print(f"  stale: {n} x {reason}")


if __name__ == "__main__":
    main()
