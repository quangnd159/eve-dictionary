"""Attach scored collocations (build/intermediate/collocations.jsonl.gz) to entries, per part of speech.

Both words must be core/common EVE entries (tier ≤ 2) with the part of speech the pattern needs.
Collocations belong to the word + part of speech, not to one sense (river bank and bank account are both
collocations of bank, noun), so they are stored at entry level: entry["collocations"][pos][label] = items.
"""
from __future__ import annotations

import sys
from collections import defaultdict

from common import INTER, read_jsonl

ORDER = {  # display order of patterns per part of speech
    "noun": ["verb + {w}", "adj + {w}", "{w} + verb", "{w} + prep", "noun + {w}", "{w} + noun"],
    "verb": ["{w} + noun", "{w} + adverb", "{w} + prep"],
    "adjective": ["adverb + {w}", "{w} + noun", "{w} + prep"],
    "adverb": ["verb + {w}", "{w} + adj"],
}


MAX_ITEMS = 8
TWIN = [("adj + {w}", "noun + {w}"), ("{w} + noun", "{w} + adj")]  # same slot, POS tagged either way (side effect)


def dedupe_twins(pats: dict) -> None:
    """A modifier tagged ADJ in some sentences and NOUN in others is listed once, under the commoner tag."""
    for x, y in TWIN:
        if x in pats and y in pats:
            fx = {i["w"]: sum(i["f"]) for i in pats[x]}
            fy = {i["w"]: sum(i["f"]) for i in pats[y]}
            pats[x] = [i for i in pats[x] if fx[i["w"]] >= fy.get(i["w"], 0)]
            pats[y] = [i for i in pats[y] if fy[i["w"]] > fx.get(i["w"], 0)]


def unique(items: list) -> list:
    """Best-first, one item per displayed text (a moved "specie" item can repeat one already under "species")."""
    seen, out = set(), []
    for x in sorted(items, key=lambda x: -x["ld"]):
        key = x.get("show", x["w"])
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def has_pos(byword: dict, w: str, pos: str) -> bool:
    e = byword.get(w)
    return e is not None and e["tier"] <= 2 and any(b["pos"] == pos for b in e.get("pos") or [])


def attach_collocations(byword: dict) -> None:
    path = INTER / "collocations.jsonl.gz"
    if not path.exists():
        print("  collocations: none built yet (run colloc_extract.py + colloc_score.py)", file=sys.stderr)
        return
    zipf = lambda w: ((byword.get(w) or {}).get("frequency") or {}).get("zipf") or 0
    minor = {"obsolete", "archaic", "dated", "rare", "dialectal", "nonstandard"}

    def own_word(w):  # has meanings of its own (species, data), not just an inflection of the lemma (children, women)
        e = byword.get(w) or {}
        return any(not minor & set(s.get("tags") or []) for b in e.get("pos") or [] for s in b.get("senses") or [])
    lemmas_of = defaultdict(set)  # inflected form -> common lemmas it belongs to (better -> good, well)
    for w, e in byword.items():
        if e["tier"] <= 2:
            for f in e.get("lookup_forms") or []:
                lemmas_of[f.lower()].add(w)
    target: dict = defaultdict(lambda: defaultdict(list))  # (entry, pos) -> label -> items
    moved = 0  # items re-homed from a mis-lemmatised headword
    for r in read_jsonl(path):
        pos = r["pos"]
        if pos not in ORDER:
            continue
        for lab in ORDER[pos]:
            for x in r["patterns"].get(lab, []):
                x = dict(x)
                form = x.pop("form", None)
                if x["pos"] != "preposition":
                    ok_lemma, ok_form = has_pos(byword, x["w"], x["pos"]), bool(form) and has_pos(byword, form, x["pos"])
                    if not (ok_lemma or ok_form):
                        continue
                    if form:
                        x["show"] = form
                        if ok_form and (not ok_lemma or (zipf(form) > zipf(x["w"]) and own_word(form))):
                            x["link"] = form  # lemmatiser slip: link to the word actually used (species, not specie)
                hw, hw_form = r["word"], x.pop("hw_form", None)
                if hw_form and has_pos(byword, hw_form, pos) and (
                        not has_pos(byword, hw, pos) or (zipf(hw_form) > zipf(hw) and own_word(hw_form))):
                    hw, hw_form = hw_form, None  # listed under "species", not "specie"; "young children" stays on child
                    moved += 1
                if hw_form and len(lemmas_of.get(hw_form, ())) > 1:
                    continue  # "better for" could belong to good or well: not shown under either
                if hw_form:  # headword used in one inflected form: show the whole phrase ("younger brother")
                    coll = x.get("show", x["w"])
                    x["show"] = f"{hw_form} {coll}" if lab.startswith("{w}") else f"{coll} {hw_form}"
                target[(hw, pos)][lab].append(x)
    n = 0
    for (hw, pos), pats in target.items():
        e = byword.get(hw)
        if not e or e["tier"] > 2 or not any(b["pos"] == pos for b in e.get("pos") or []):
            continue
        dedupe_twins(pats)
        pats = {lab: unique(items)[:MAX_ITEMS] for lab in ORDER[pos] if (items := pats.get(lab))}
        if pats:
            e.setdefault("collocations", {})[pos] = pats
            n += 1
            for s in ("finewiki", "fineweb-edu"):
                if s not in e["sources"]:
                    e["sources"] = sorted(e["sources"] + [s])
    print(f"  collocations: attached to {n:,} (word, POS) pairs ({moved:,} moved from a mis-lemmatised headword)",
          file=sys.stderr)
