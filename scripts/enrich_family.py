"""Word families from Open English WordNet derivation links (decide → decision, decisive, decisively).

Members are reached in at most two hops over curated derivation/pertainym links, must share the headword's
stem (WordNet also links by meaning: child → puerile), be core or common EVE entries (tier ≤ 2) and have
Zipf ≥ 2.5. Gerunds/participles that are just inflections of another member
(deciding, smiling) are dropped, as is the headword itself.
"""
from __future__ import annotations

import sys
from collections import defaultdict

from common import INTER, read_jsonl
from wordfreq import zipf_frequency

ORDER = {"verb": 0, "noun": 1, "adjective": 2, "adverb": 3}
MAX_MEMBERS = 8
MIN_ZIPF = 2.5


def same_stem(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= 3 and n >= 0.5 * min(len(a), len(b))


def attach_family(byword: dict) -> None:
    rel = defaultdict(set)
    for r in read_jsonl(INTER / "oewn.jsonl.gz"):
        rel[(r["lemma"], r["pos"])] = {tuple(x) for x in r["related"]}
    n = 0
    for w, e in byword.items():
        if e["tier"] > 2 or " " in w:
            continue
        starts = {(w, b["pos"]) for b in e.get("pos") or [] if (w, b["pos"]) in rel}
        if not starts:
            continue
        seen, frontier = set(starts), set(starts)
        for _ in range(2):
            frontier = {y for x in frontier for y in rel.get(x, ())} - seen
            seen |= frontier
        words = {x[0] for x in seen}
        members = {}
        for m, pos in seen:
            if m.lower() == w.lower() or " " in m or m not in byword or byword[m]["tier"] > 2:
                continue
            if not same_stem(w, m) or zipf_frequency(m, "en") < MIN_ZIPF:
                continue  # WordNet "derivation" also links synonyms by meaning (child → puerile)
            if any(fo["lemma"] in words for fo in byword[m].get("form_of") or []):
                continue  # "deciding", "smiling": inflections, not family members
            if m not in members or ORDER.get(pos, 9) < ORDER.get(members[m], 9):
                members[m] = pos
        if members:
            fam = sorted(members.items(), key=lambda x: (ORDER.get(x[1], 9), -zipf_frequency(x[0], "en")))[:MAX_MEMBERS]
            e["family"] = [{"word": m, "pos": p} for m, p in fam]
            if "oewn" not in e["sources"]:
                e["sources"] = sorted(e["sources"] + ["oewn"])
            n += 1
    print(f"  oewn: word families for {n:,} entries", file=sys.stderr)
