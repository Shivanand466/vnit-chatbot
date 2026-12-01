"""
Tests for the answer memory (answer_cache.py, Runbook 12).

The memory may only ever replay an answer that is provably still current, so
most of these tests are about it saying no: a changed source document, a newer
notice on the same topic (the extension-notice case), an expired answer, a
different student or language, and the answers it must never save. No API key
and no internet: the AI is the scripted fake from test_agent_v2.py, the first
search is replaced by a fixed result, and the memory and the raw documents
live in a temporary folder. test_agentic.py runs these too.

    python test_answer_cache.py
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import agent
import answer_cache
import respond
import tools
from test_agent_v2 import FakeLLM, reply, with_env

QUESTION = "What is the hostel fee for first year B.Tech girls for the Winter 2026 session?"
GIRLS_URL = "https://drive.google.com/file/d/girls-fee-test/view"
GIRLS = {"text": "HOSTEL FEES FOR FIRST YEAR GIRLS ADMITTED IN YEAR 2026-27. For Girls : Total amount of "
                 "Rs. 32650/- for the Winter 2026 session.",
         "title": "HOSTEL FEES FOR FIRST YEAR GIRLS ADMITTED IN YEAR 2026-27", "source_url": GIRLS_URL,
         "fetched": "2026-04-10", "rerank": 6.0, "score": 0.7}
ANSWER = "The hostel fee for first year B.Tech girls for Winter 2026 is **Rs. 32,650** [P1]."


def report(*results):
    return {"question": QUESTION, "sub_questions": [
        {"sub_question": QUESTION, "results": list(results or [GIRLS]), "conflict_warning": None}]}


class Sandbox:
    """A temporary memory file and raw-documents folder, the memory switched on, the first search fixed."""

    def __init__(self, results=None):
        self.results = results
        self.tool_calls = 0
        self.searches = 0

    def __enter__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="answer-cache-test-"))
        raw = self.dir / "raw"
        raw.mkdir()
        self.doc = raw / "doc_girls_fee_test.txt"
        self.doc.write_text(f"SOURCE_URL: {GIRLS_URL}\nTITLE: {GIRLS['title']}\nFETCHED: 2026-04-10\n---\n"
                            f"{GIRLS['text']}\n", encoding="utf-8")
        self.saved = {"raw": answer_cache.RAW, "search": agent.answer, "tool": tools.run_tool,
                      "env": {k: os.environ.get(k) for k in ("ANSWER_CACHE", "ANSWER_CACHE_DB", "GENAI_API_KEY",
                                                             "CRAG_GATE", "LOOKUP_TABLE", "AGENT_FAKE_LLM")}}
        answer_cache.RAW = raw
        _forget_caches()
        os.environ.update({"ANSWER_CACHE": "on", "ANSWER_CACHE_DB": str(self.dir / "memory.sqlite"),
                           "GENAI_API_KEY": "test-key", "CRAG_GATE": "off", "LOOKUP_TABLE": "off"})
        os.environ.pop("AGENT_FAKE_LLM", None)
        def search(q, k=7):
            self.searches += 1
            return report(*(self.results or [GIRLS]))
        agent.answer = search
        real_tool = self.saved["tool"]

        def counted(*a, **kw):
            self.tool_calls += 1
            return real_tool(*a, **kw)
        tools.run_tool = counted
        return self

    def __exit__(self, *exc):
        answer_cache.RAW, agent.answer, tools.run_tool = self.saved["raw"], self.saved["search"], self.saved["tool"]
        _forget_caches()
        for k, v in self.saved["env"].items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _forget_caches():
    answer_cache._raw_index.clear()
    answer_cache._hashes.clear()


def ask(question=QUESTION, **kw):
    """One question through the real respond.answer with the scripted AI; (reply, AI calls made)."""
    with FakeLLM([reply(ANSWER)] * 4) as fake:
        out = respond.answer(question, use_agent=True, **kw)
    return out, len(fake.sent)


def _memory_lines(out):
    return [t["text"] for t in out["trace"] if t.get("step") == "memory"]


# ---------------------------------------------------------------------------

def test_same_question_twice_is_answered_from_memory():
    with Sandbox() as box:
        first, first_calls = ask()
        assert first["mode"].startswith("agent"), first["mode"]
        assert first["verification"]["verdict"] == "verified", first["verification"]
        assert first_calls > 0
        tools_before = box.tool_calls
        second, second_calls = ask()
    assert second["mode"].startswith("memory (answered on "), second["mode"]
    assert second_calls == 0, "a memory hit must not call the AI"
    assert box.tool_calls == tools_before, "a memory hit must not run any tool"
    assert second["answer"] == first["answer"]
    assert second["trace"][0]["text"].startswith("I answered this same question on "), second["trace"][0]
    assert "Original steps:" in _memory_lines(second)
    assert second["memory"]["checks_passed"] and second["memory"]["answered_at"]


def test_unchanged_documents_need_no_search_and_changed_ones_get_one():
    with Sandbox() as box:
        ask()
        before = box.searches
        hit, _ = ask()
        assert hit["mode"].startswith("memory") and box.searches == before, "nothing changed: no search"
        assert any("no search was needed" in line for line in _memory_lines(hit)), _memory_lines(hit)
        (box.doc.parent / "doc_unrelated_test.txt").write_text(
            "SOURCE_URL: https://vnit.ac.in/some-other-notice/\nTITLE: Sports week\nFETCHED: 2026-12-01\n---\n"
            "Sports week schedule.\n", encoding="utf-8")
        checked, calls = ask()
    assert checked["mode"].startswith("memory"), checked["mode"]
    assert box.searches == before + 1 and calls == 0, "documents changed: one search, still no AI call"
    assert any("found no newer document" in line for line in _memory_lines(checked)), _memory_lines(checked)


def test_different_details_or_language_is_a_miss():
    with Sandbox():
        ask("What is the hostel fee for first year B.Tech for the Winter 2026 session?", profile={"gender": "girls"})
        boys, calls = ask("What is the hostel fee for first year B.Tech for the Winter 2026 session?",
                          profile={"gender": "boys"})
    assert not boys["mode"].startswith("memory"), boys["mode"]
    assert calls > 0
    same = {"programme": "btech", "gender": "girls"}
    assert answer_cache.make_key(QUESTION, same, "en") != answer_cache.make_key(QUESTION, same, "hi")
    assert answer_cache.make_key(QUESTION, same, "en") != answer_cache.make_key(QUESTION, {"programme": "btech"}, "en")
    assert answer_cache.make_key("What is the HOSTEL fee?!", {}, "en") == answer_cache.make_key("what is the hostel fee", {}, "en")


def test_changed_source_document_is_stale():
    with Sandbox() as box:
        ask()
        box.doc.write_text(box.doc.read_text(encoding="utf-8") + "Revised: Rs. 34000/-\n", encoding="utf-8")
        again, calls = ask()
    assert not again["mode"].startswith("memory"), again["mode"]
    assert calls > 0
    assert any("its source document changed" in line for line in _memory_lines(again)), _memory_lines(again)


def test_extension_notice_makes_it_stale():
    with Sandbox() as box:
        ask()
        tomorrow = (datetime.now() + timedelta(days=1)).date().isoformat()
        extension = {"text": "Extension of the last date for payment of hostel fees for first year girls, Winter 2026.",
                     "title": "Extension of last date for hostel fee payment (Winter 2026)",
                     "source_url": "https://drive.google.com/file/d/extension-notice/view",
                     "fetched": tomorrow, "rerank": 6.5, "score": 0.8}
        box.results = [GIRLS, extension]
        # The notice arrives as a new document in data/raw, as a real one would.
        (box.doc.parent / "doc_extension_test.txt").write_text(
            f"SOURCE_URL: {extension['source_url']}\nTITLE: {extension['title']}\nFETCHED: {tomorrow}\n---\n"
            f"{extension['text']}\n", encoding="utf-8")
        again, calls = ask()
    assert not again["mode"].startswith("memory"), again["mode"]
    assert calls > 0
    lines = _memory_lines(again)
    assert any("a newer document on this topic appeared" in l and "Extension of last date" in l for l in lines), lines


def test_age_limits():
    with Sandbox():
        fee = {"question": QUESTION, "answer": ANSWER, "mode": "agent v2 (m)", "sources": [{"url": GIRLS_URL}],
               "verification": {"verdict": "verified"}, "trace": []}
        key = answer_cache.make_key(QUESTION, {}, "en")
        answer_cache.store(key, fee, "fees", report(), now=datetime.now() - timedelta(days=4))
        entry, why = answer_cache.candidate(key)
        assert entry is None and "older than the 3-day limit" in why, why

        people = dict(fee, question="Who is the Registrar of VNIT?",
                      answer="The Registrar of VNIT is Shri Sachin Sakharam Bhalerao [P1].")
        key2 = answer_cache.make_key(people["question"], {}, "en")
        answer_cache.store(key2, people, "people", report(), now=datetime.now() - timedelta(days=10))
        entry, why = answer_cache.candidate(key2)
        assert entry is not None and why is None, why
        assert answer_cache.still_current(entry, report()) is None


def test_untrustworthy_answers_are_not_saved():
    good = {"question": QUESTION, "answer": ANSWER, "mode": "agent v2 (m)", "sources": [],
            "verification": {"verdict": "verified"}, "trace": []}
    assert answer_cache.why_not_storable(good) is None
    cases = {
        "refusal": dict(good, answer="I couldn't find this in VNIT's documents.",
                        verification={"verdict": "refused"}),
        "warning": dict(good, verification={"verdict": "unsupported"}),
        "clarify": dict(good, mode="clarify", clarify={"choices": []}),
        "today tool": dict(good, trace=[{"step": "tool", "tool": "today", "text": "Today is 1 Dec 2026."}]),
        "live page": dict(good, trace=[{"step": "tool", "tool": "fetch_vnit_page", "text": "Opened a page."}]),
        "hand-off": dict(good, trace=[{"step": "handoff", "text": "added who to contact"}]),
        "quoted passages": dict(good, mode="extractive (no GENAI_API_KEY set)"),
        "general": dict(good, mode="general (m)"),
        "greeting": dict(good, mode="direct (greeting)"),
    }
    with Sandbox():
        for name, bad in cases.items():
            assert answer_cache.why_not_storable(bad), name
            assert answer_cache.store(answer_cache.make_key(name, {}, "en"), bad, "fees", report()) is False, name
        assert answer_cache.stats()["entries"] == 0


def test_fresh_skips_the_memory():
    with Sandbox():
        ask()
        again, calls = ask(fresh=True)
    assert not again["mode"].startswith("memory"), again["mode"]
    assert calls > 0


def test_memory_hit_streams_steps_then_the_whole_answer():
    events = []
    with Sandbox():
        ask()
        with FakeLLM([]):
            out = respond.answer(QUESTION, use_agent=True, emit=lambda e, d: events.append((e, d)))
    assert out["mode"].startswith("memory"), out["mode"]
    kinds = [e for e, _ in events]
    tokens = [d for e, d in events if e == "token"]
    assert tokens == [out["answer"]], "a memory hit sends the answer once, whole"
    assert kinds.index("token") > max(i for i, k in enumerate(kinds) if k == "step" and
                                      events[i][1].get("step") == "memory")


def test_memory_is_off_without_an_ai_and_in_measurements():
    assert with_env({"ANSWER_CACHE": "on", "GENAI_API_KEY": None, "AGENT_FAKE_LLM": None},
                    answer_cache.enabled) is False
    assert with_env({"ANSWER_CACHE": "on", "GENAI_API_KEY": "k"}, answer_cache.enabled) is True
    assert with_env({"AGENT_FAKE_LLM": "on", "ANSWER_CACHE_DB": None}, answer_cache.db_path).name \
        == "answer_cache_fake_llm.sqlite"
    saved = os.environ.get("ANSWER_CACHE")
    try:
        import check_answers  # noqa: F401  (importing it switches the memory off)
        assert os.environ["ANSWER_CACHE"] == "off"
        assert with_env({"GENAI_API_KEY": "k"}, answer_cache.enabled) is False
    finally:
        if saved is None:
            os.environ.pop("ANSWER_CACHE", None)
        else:
            os.environ["ANSWER_CACHE"] = saved


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS  {name}")
            except Exception as e:  # report every test, not just the first failure
                failed += 1
                print(f"FAIL  {name}: {type(e).__name__}: {e}")
    print(f"\n{sum(n.startswith('test_') for n in globals()) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
