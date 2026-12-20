"""The AI learner layer (sources/ai/learner*.jsonl, written by ai_learner.py) and what it settles about FVDP.

Each entry gets `learner`: the senses a learner needs, most common first, each with a plain-English definition,
grammar and register labels, Vietnamese equivalents and one example with its translation. All of it is
model-written and labelled as such wherever it is shown.

The same answer says, for each FVDP / Vietnamese Wiktionary meaning, which Wiktionary sense it translates. That
settles what merge.py cannot (FVDP splits meanings by part of speech, Wiktionary by etymology; homographs stay
unpaired): a meaning matched to a sense moves onto that sense, with its examples (only its right part when it runs
into a garbled tail; the model may only cut pieces, which ai_learner.py checks); one the model judged garbled or
belonging to another word is dropped; the rest stay where they were. A block left with nothing is removed.

Refs are stored as gloss and meaning text, so an answer still attaches after the sources are rebuilt; a sense whose
refs no longer exist is skipped, and counted.
"""
from __future__ import annotations

import json
import sqlite3
import sys

from common import INTER, SOURCES, read_jsonl

# one file per generation run; answers regenerated after review (learner-fixes*.jsonl) replace earlier ones
LEARNER = sorted((SOURCES / "ai").glob("learner*.jsonl"), key=lambda p: ("fixes" in p.name, p.name))
PRE_AI = INTER / "pre_ai.sqlite"


def snapshot(byword: dict) -> None:
    """Entries as they are before this step, which is what ai_learner.py shows the model."""
    if PRE_AI.exists():
        PRE_AI.unlink()
    con = sqlite3.connect(PRE_AI)
    con.execute("CREATE TABLE entries(headword TEXT PRIMARY KEY, data TEXT)")
    con.executemany("INSERT INTO entries VALUES(?, ?)",
                    ((w, json.dumps(e, ensure_ascii=False)) for w, e in byword.items() if e["tier"] <= 2))
    con.commit()
    con.close()


def attach_learner(byword: dict) -> None:
    snapshot(byword)
    if not LEARNER:
        print("  ai: no learner layer yet", file=sys.stderr)
        return
    answers = {}
    for path in LEARNER:
        for r in read_jsonl(path):
            answers[r["headword"]] = r  # a later answer for the same word replaces an earlier one
    n = stale = moved = dropped = gone = trimmed = 0
    for w, r in answers.items():
        e = byword.get(w)
        if not e or e.get("variant_of"):
            continue
        by_gloss = {}
        for b in e.get("pos") or []:
            for s in b["senses"]:
                by_gloss.setdefault(s["gloss"], s)
        senses = []
        for s in r["senses"]:
            if not all(g in by_gloss for g in s["refs"]):
                stale += 1
                continue
            senses.append({k: s[k] for k in ("pos", "def", "grammar", "label", "vi", "ex") if s.get(k)})
        if not senses:
            continue
        e["learner"] = senses
        n += 1
        verdict = r.get("fvdp") or {}
        for b in e.get("pos") or []:
            groups = []
            for g in b.get("vi") or []:
                keep = []
                for m in g["meanings"]:
                    v = verdict.get(m["vi"])
                    text = m["vi"]
                    if isinstance(v, list):  # only part of the line is right: [sense gloss, that part]
                        v, text = v
                        trimmed += 1
                    if v == "wrong":
                        dropped += 1
                    elif v and v != "none" and v in by_gloss:
                        s = by_gloss[v]
                        if text not in s.setdefault("vi", []):
                            s["vi"].append(text)
                        if m.get("examples"):
                            s.setdefault("vi_examples", []).extend(m["examples"])
                        moved += 1
                    else:
                        keep.append({**m, "vi": text} if text != m["vi"] else m)
                if keep:
                    groups.append({**g, "meanings": keep})
            b["vi"] = groups
        before = len(e["pos"])
        e["pos"] = [b for b in e["pos"] if b["senses"] or b.get("vi") or b.get("examples_vi")]
        gone += before - len(e["pos"])
        if "ai" not in e["sources"]:
            e["sources"] = sorted(e["sources"] + ["ai"])
    print(f"  ai: learner layer on {n:,} entries; {moved:,} Vietnamese meanings moved onto their sense, "
          f"{trimmed:,} of them trimmed of a garbled part, {dropped:,} dropped as garbled or another word's, {gone:,} emptied blocks removed; "
          f"{stale:,} senses skipped (refs gone)", file=sys.stderr)
