"""Open English WordNet (2025 edition, CC BY 4.0) → derivational word-family links.

Writes build/intermediate/oewn.jsonl.gz: one row per (lemma, pos) with its directly derived/pertaining
lemmas (symmetric; curated `derivation` and `pertainym` relations only) and its synset co-members
(used to confirm Wiktionary synonyms).
"""
from __future__ import annotations

import gzip
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

from common import INTER, SOURCES, write_jsonl

POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}


def main():
    sense_of, links, members, similar = {}, [], defaultdict(set), []
    with gzip.open(SOURCES / "oewn" / "english-wordnet-2025.xml.gz") as f:
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag == "Synset":
                for r in el.findall("SynsetRelation"):
                    if r.get("relType") == "similar":  # adjective clusters: beautiful ~ lovely, gorgeous
                        similar.append((el.get("id"), r.get("target")))
                el.clear()
                continue
            if el.tag != "LexicalEntry":
                continue
            lem = el.find("Lemma")
            key = (lem.get("writtenForm"), POS.get(lem.get("partOfSpeech"), "other"))
            for s in el.findall("Sense"):
                sense_of[s.get("id")] = key
                members[s.get("synset")].add(key)
                for r in s.findall("SenseRelation"):
                    if r.get("relType") in ("derivation", "pertainym"):
                        links.append((s.get("id"), r.get("target")))
            el.clear()
    rel = defaultdict(set)
    for a, b in links:
        if a in sense_of and b in sense_of and sense_of[a][0] != sense_of[b][0]:
            rel[sense_of[a]].add(sense_of[b])
            rel[sense_of[b]].add(sense_of[a])
    syn = defaultdict(set)
    for x, y in similar:
        for k in members.get(x, ()):
            syn[k] |= {w for w, p in members.get(y, ()) if w != k[0] and p == k[1]}
        for k in members.get(y, ()):
            syn[k] |= {w for w, p in members.get(x, ()) if w != k[0] and p == k[1]}
    for keys in members.values():
        for k in keys:
            syn[k] |= {w for w, p in keys if w != k[0] and p == k[1]}
    rows = [{"lemma": w, "pos": p, "related": sorted([list(x) for x in rel.get((w, p), ())]),
             "synonyms": sorted(syn.get((w, p), ()))} for (w, p) in sorted(set(rel) | set(syn))]
    n = write_jsonl(INTER / "oewn.jsonl.gz", rows)
    print(f"oewn: {len(links):,} derivation/pertainym links -> {n:,} lemmas", file=sys.stderr)


if __name__ == "__main__":
    main()
