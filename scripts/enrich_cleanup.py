"""Quality fixes on merged entries (Wiktextract artefacts and noise).

Synonyms: Wiktionary proposes, WordNet confirms. Block-level (thesaurus-style) synonyms must share a
WordNet synset or adjective cluster with the word; sense-level synonyms must be WordNet-confirmed or a
core (tier-1) word with the same part of speech.
"""
from __future__ import annotations

import re
import sys

from common import INTER, read_jsonl

NOT_EXAMPLE = re.compile(r"^(Near-synonyms?|Synonyms?|Antonyms?|Hypernyms?|Hyponyms?|Coordinate terms?|"
                         r"Meronyms?|Holonyms?|Troponyms?|See also|Compare)\s*:", re.I)


def known(byword: dict, x: str) -> bool:
    """A real EVE entry a learner would meet: core/common word, or any multi-word EVE entry."""
    e = byword.get(x)
    return e is not None and (e["tier"] <= 2 or " " in x)


def core_same_pos(byword: dict, x: str, pos: str) -> bool:
    e = byword.get(x)
    return e is not None and e["tier"] == 1 and any(blk["pos"] == pos for blk in e.get("pos") or [])


def load_wordnet_synonyms() -> dict:
    return {(r["lemma"], r["pos"]): set(r["synonyms"]) for r in read_jsonl(INTER / "oewn.jsonl.gz") if r["synonyms"]}


def cleanup(byword: dict) -> None:
    wn = load_wordnet_synonyms()
    n_ex = n_self = n_der = 0
    for w, e in byword.items():
        lw = w.lower()
        for b in e.get("pos") or []:
            for s in b.get("senses") or []:
                exs = s.get("examples")
                if exs:
                    keep = [x for x in exs if not NOT_EXAMPLE.match(x["text"])]
                    n_ex += len(exs) - len(keep)
                    if keep:
                        s["examples"] = keep
                    else:
                        s.pop("examples")
                for k in ("synonyms", "antonyms"):
                    if s.get(k):
                        kept = [x for x in s[k] if x.lower() != lw and known(byword, x)
                                and (x in wn.get((w, b["pos"]), ()) or k == "antonyms" or core_same_pos(byword, x, b["pos"]))]
                        n_self += len(s[k]) - len(kept)
                        s[k] = kept
                        if not kept:
                            s.pop(k)
            for k in ("synonyms", "antonyms"):
                if b.get(k):
                    kept = [x for x in b[k] if x.lower() != lw and known(byword, x)
                            and (k == "antonyms" or x in wn.get((w, b["pos"]), ()))]
                    n_self += len(b[k]) - len(kept)
                    b[k] = kept
                    if not kept:
                        b.pop(k)
            if b.get("derived"):
                # keep derived terms that are real, reasonably common EVE entries (drops "eggstraordinary")
                kept = [d for d in b["derived"] if d in byword and byword[d]["tier"] <= 2]
                n_der += len(b["derived"]) - len(kept)
                b["derived"] = kept
                if not kept:
                    b.pop("derived")
    print(f"  cleanup: removed {n_ex:,} non-example lines, {n_self:,} self/obscure synonyms, {n_der:,} rare/unknown derived terms",
          file=sys.stderr)
