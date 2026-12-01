"""Score collocation candidates and keep only the reliable ones.

    python scripts/colloc_score.py            -> build/intermediate/collocations.jsonl.gz

Reads build/colloc/<corpus>-*.pkl (from colloc_extract.py). A pair is kept only if:
  * it occurs in BOTH corpora (FineWiki and FineWeb-Edu) with ≥ MIN_F occurrences in ≥ MIN_DOCS documents each
  * its pooled logDice (Rychlý 2008) is ≥ MIN_LOGDICE: the pair is strongly associated
  * its lift (observed / expected count within the pattern) is ≥ MIN_LIFT[pattern]: the pair is not just two
    frequent words meeting (very + important, make + in "made in 1990", role + of are rejected; depend + on,
    effect + on, problems + arise are kept)
  * prepositional patterns: the preposition takes ≥ MIN_PREP_SHARE of that word's prepositional uses, and the
    word is followed by it in ≥ MIN_PREP_RATE of all its occurrences (role in 13%, effect on 15%: dependent
    prepositions; women with 3%, plants in 4%: free modifiers), or ≥ MIN_PREP_RATE_STRONG with lift ≥ 6
    (attention to)
  * the collocate is not a determiner-like adjective (other, such, same, own …), a vague noun (thing, way …),
    or a grammatical / sentence adverb (very, more, so, usually, finally …) that combines with almost anything
EVE-specific checks (both words are core/common entries with the right part of speech) happen in
enrich_collocations.py during the merge.
Each kept pair carries counts, logDice and, where available, a short Wikipedia example sentence. When ≥ FORM_SHARE
of a pair's occurrences use one inflected form of a word, that form is recorded for display: "form" for the
collocate (native → species), "hw_form" for the headword (young → "younger brother").
"""
from __future__ import annotations

import math
import pickle
import sys
from collections import defaultdict

from common import BUILD, INTER, write_jsonl

MIN_F, MIN_DOCS, MIN_LOGDICE, MIN_PREP_SHARE = 3, 3, 6.0, 0.15
MIN_PREP_RATE, MIN_PREP_RATE_STRONG, STRONG_LIFT = 0.06, 0.03, 6.0
LIGHT_VERB_LIFT = {"have": 6.0}  # "have" + noun is mostly free (have a period); keep have an effect / impact
FORM_SHARE = 0.9
MAX_PER_PATTERN = 20  # trimmed further after the EVE-entry checks in enrich_collocations.py
CORPORA = ("finewiki", "fineweb-edu")
COLLOC_DIR = BUILD / (sys.argv[1] if len(sys.argv) > 1 else "colloc")  # e.g. "colloc-pilot"
VAGUE_ADJ = set("""other such same own enough many few several various certain more most much less least next last first second
third following previous former latter only whole entire total overall additional further extra main new old good
bad big small great little large high low different similar particular specific general possible able""".split())
VAGUE_N = set("way thing time lot number kind type part one use".split())
GRAM_ADV = set("""most more less least as so too very much enough quite rather how really pretty fairly still also even just
only not never always already then now here there almost nearly far well usually generally eventually originally finally
simply actually initially subsequently previously recently currently typically normally commonly traditionally primarily
mainly mostly largely partly particularly especially specifically certainly probably possibly clearly apparently
obviously essentially basically ultimately officially reportedly allegedly early likely frequently occasionally rarely
often sometimes later formerly presumably supposedly unfortunately fortunately interestingly notably additionally
consequently accordingly similarly likewise newly further again thus therefore however surely seemingly perhaps maybe
indeed undoubtedly arguably admittedly evidently hopefully ostensibly purportedly reputedly undeniably unquestionably
apparently definitely necessarily presently""".split())
KEEP_DEGREE = {"particularly", "especially"}  # informative before adjectives (particularly important), not after verbs
MIN_LIFT = {"V_PREP": 3.0, "ADJ_PREP": 3.0, "N_PREP": 3.0, "N_V": 8.0}
MIN_LIFT_DEFAULT = 2.5
# pattern -> (slot-0 POS, slot-1 POS); slot 0/1 follow colloc_extract's (rel, a, b) order
PATTERN_POS = {"V_OBJ": ("verb", "noun"), "N_V": ("noun", "verb"), "ADJ_N": ("adjective", "noun"),
               "N_N": ("noun", "noun"), "ADV_ADJ": ("adverb", "adjective"), "V_ADV": ("verb", "adverb"),
               "V_PREP": ("verb", "preposition"), "ADJ_PREP": ("adjective", "preposition"),
               "N_PREP": ("noun", "preposition")}
# which slot is the headword under which a pattern is listed, and the label shown
VIEWS = [  # (pattern, headword slot, label)
    ("V_OBJ", 1, "verb + {w}"), ("ADJ_N", 1, "adj + {w}"), ("N_N", 1, "noun + {w}"), ("N_N", 0, "{w} + noun"),
    ("N_V", 0, "{w} + verb"), ("N_PREP", 0, "{w} + prep"),
    ("V_OBJ", 0, "{w} + noun"), ("V_ADV", 0, "{w} + adverb"), ("V_PREP", 0, "{w} + prep"),
    ("ADJ_N", 0, "{w} + noun"), ("ADV_ADJ", 1, "adverb + {w}"), ("ADJ_PREP", 0, "{w} + prep"),
    ("ADV_ADJ", 0, "{w} + adj"), ("V_ADV", 1, "verb + {w}"),
]


def load(corpus: str):
    # [count, n_docs, n inflected slot a, n inflected slot b, inflected form a, inflected form b]
    counts, marg, examples, tokens = defaultdict(lambda: [0, 0, 0, 0, "", ""]), defaultdict(int), {}, 0
    for p in sorted(COLLOC_DIR.glob(f"{corpus}-*.pkl")):
        d = pickle.load(open(p, "rb"))
        tokens += d["tokens"]
        for k, v in d["counts"].items():
            acc = counts[k]
            acc[0] += v[0]
            acc[1] += v[1]
            if len(v) > 2:
                acc[2] += v[2]
                acc[3] += v[3]
                acc[4] = acc[4] or v[4]
                acc[5] = acc[5] or v[5]
        for k, v in d["marg"].items():
            marg[k] += v
        for k, v in d["examples"].items():
            cands = [v] if v and isinstance(v[0], str) else v  # pilot files stored a single (text, spans)
            examples.setdefault(k, []).extend(tuple(c) for c in cands)
    return counts, marg, examples, tokens


def main():
    data = {c: load(c) for c in CORPORA}
    print("  tokens: " + ", ".join(f"{c} {data[c][3]:,}" for c in CORPORA), file=sys.stderr)
    (cw, mw, ex, _), (cb, mb, _, _) = data["finewiki"], data["fineweb-edu"]
    head_total = defaultdict(int)  # prepositional share denominator: all prep uses of the head word
    rel_total = defaultdict(int)   # all pairs per pattern, for lift
    occ = defaultdict(int)         # (POS, lemma) occurrences over all patterns: prepositional attachment rate
    for m in (mw, mb):
        for (rel, slot, lemma), n in m.items():
            occ[(PATTERN_POS[rel][slot], lemma)] += n
    for (rel, a, b), (c, *_) in list(cw.items()) + list(cb.items()):
        rel_total[rel] += c
        if rel.endswith("_PREP"):
            head_total[(rel, a)] += c

    kept, stats = [], defaultdict(int)
    empty = [0, 0, 0, 0, "", ""]
    for key, vw in cw.items():
        rel, a, b = key
        vb = cb.get(key, empty)
        (fw, dw), (fb, db) = vw[:2], vb[:2]
        if min(fw, fb) < MIN_F or min(dw, db) < MIN_DOCS:
            stats["not frequent in both corpora"] += 1
            continue
        pa, pb = PATTERN_POS[rel]
        if (rel == "ADJ_N" and a in VAGUE_ADJ) or (pb == "noun" and b in VAGUE_N) or (pa == "noun" and a in VAGUE_N):
            stats["vague word"] += 1
            continue
        adv = a if rel == "ADV_ADJ" else b if rel == "V_ADV" else None
        if adv and adv in GRAM_ADV and not (rel == "ADV_ADJ" and adv in KEEP_DEGREE):
            stats["grammatical adverb"] += 1
            continue
        f = fw + fb
        fx = mw.get((rel, 0, a), 0) + mb.get((rel, 0, a), 0)
        fy = mw.get((rel, 1, b), 0) + mb.get((rel, 1, b), 0)
        ld = 14 + math.log2(2 * f / (fx + fy))
        if ld < MIN_LOGDICE:
            stats["weak association"] += 1
            continue
        lift = f * rel_total[rel] / (fx * fy)
        if lift < MIN_LIFT.get(rel, MIN_LIFT_DEFAULT):
            stats["chance co-occurrence"] += 1
            continue
        if rel == "V_OBJ" and lift < LIGHT_VERB_LIFT.get(a, 0):
            stats["chance co-occurrence"] += 1
            continue
        if rel.endswith("_PREP"):
            rate = f / max(occ[(pa, a)], 1)
            if (f / head_total[(rel, a)] < MIN_PREP_SHARE or
                    not (rate >= MIN_PREP_RATE or (rate >= MIN_PREP_RATE_STRONG and lift >= STRONG_LIFT))):
                stats["preposition not dependent"] += 1
                continue
        forms = [(vw[4 + i] or vb[4 + i]) if (vw[2 + i] + vb[2 + i]) >= FORM_SHARE * f else None for i in (0, 1)]
        kept.append((rel, a, b, round(ld, 2), [fw, fb], [dw, db], ex.get(key), forms))
    print(f"  kept {len(kept):,} collocations; rejected {dict(stats)}", file=sys.stderr)

    by_word = defaultdict(lambda: defaultdict(list))
    for rel, a, b, ld, f, d, e, forms in kept:
        for pat, slot, label in VIEWS:
            if pat != rel:
                continue
            hw, coll = (a, b) if slot == 0 else (b, a)
            pos = PATTERN_POS[rel][slot]
            item = {"w": coll, "pos": PATTERN_POS[rel][1 - slot], "ld": ld, "f": f, "docs": d}
            if forms[1 - slot]:
                item["form"] = forms[1 - slot]
            if forms[slot]:
                item["hw_form"] = forms[slot]
            if e:  # candidates are ranked best-first within each shard; take the shortest of the top ones
                text, spans = min(e[:3], key=lambda c: len(c[0]))
                item["ex"] = {"text": text, "bold": spans, "src": "finewiki"}
            by_word[(hw, pos)][label].append(item)
    rows = []
    for (hw, pos), pats in sorted(by_word.items()):
        out = {}
        for label, items in pats.items():
            items.sort(key=lambda x: (-x["ld"], -sum(x["f"])))
            out[label] = items[:MAX_PER_PATTERN]
        rows.append({"word": hw, "pos": pos, "patterns": out})
    n = write_jsonl(INTER / "collocations.jsonl.gz", rows)
    print(f"  collocations for {n:,} (word, POS) pairs -> {INTER / 'collocations.jsonl.gz'}", file=sys.stderr)


if __name__ == "__main__":
    main()
