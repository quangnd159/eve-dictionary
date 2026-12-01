"""Attach Tatoeba English–Vietnamese example sentences to headwords and parts of speech.

A sentence is attached to (headword, POS block) only when every check agrees:
  1. spaCy (transformer) tags the token NOUN/VERB/ADJ/ADV and lemmatises it to the headword
  2. our own inflection tables agree: the surface form is the headword itself or a known form of it
  3. the entry has a block for that part of speech
  4. phrasal verbs: a verb with a particle ("took … off") goes to the phrasal-verb entry
     ("take off") if it exists, and is never shown as an example of the bare verb
  5. homographs with several blocks of the same POS (bank¹ money / bank² river): the Vietnamese
     sentence must share syllables with exactly one block's Vietnamese meanings; otherwise skipped
Ranking prefers proofread (OK-tagged), mid-length sentences without proper names.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict

from common import INTER, read_jsonl

UPOS = {"NOUN": "noun", "VERB": "verb", "ADJ": "adjective", "ADV": "adverb"}
MAX_PER_BLOCK = 3
SYL = re.compile(r"[^\W\d_]+", re.UNICODE)
# sentences touching these are not used as examples, except in the entries for these words themselves
EXPLICIT = set("""sex sexual sexy orgasm penis vagina porn pornography masturbate masturbation nude naked rape
erection ejaculate ejaculation condom fuck fucking shit bitch dick pussy whore slut boob horny injaculation""".split())
VI_STOP = set("của và là có một những các được cho với trong không người này đã đang sẽ thì mà ở ra vào lên đi làm cái".split())


def vi_syllables(s: str) -> set[str]:
    return {x for x in SYL.findall(s.lower()) if x not in VI_STOP}


def block_vi(block: dict) -> set[str]:
    out = set()
    for g in block.get("vi") or []:
        for m in g["meanings"]:
            out |= vi_syllables(re.sub(r"\([^)]*\)", " ", m["vi"]))
    for s in block.get("senses") or []:
        for v in s.get("vi") or []:
            out |= vi_syllables(v)
    return out


def pick_homograph(e: dict, blocks: list[int], vi_syl: set[str]) -> int | None:
    """Choose among same-POS etymology blocks, or None when the evidence is not clear."""
    overlap = sorted(((len(vi_syl & block_vi(e["pos"][k])), k) for k in blocks), reverse=True)
    vi_winner = overlap[0][1] if overlap[0][0] > overlap[1][0] else None
    sizes = {k: len(e["pos"][k].get("senses") or []) for k in blocks}
    big = max(blocks, key=lambda k: sizes[k])
    dominant = big if all(k == big or (sizes[k] <= 2 and sizes[big] >= 3 * sizes[k]) for k in blocks) else None
    if vi_winner is not None and (dominant is None or vi_winner == dominant or overlap[0][0] >= 2):
        return vi_winner
    return dominant


def score(r: dict) -> float:
    words = len(r["en"].split())
    propn = sum(1 for t in r["toks"] if t[3] == "PROPN")
    return abs(words - 8) + 3 * propn - 2 * r["ok"] + (4 if words > 15 else 0)


def attach_examples(byword: dict, forms: list) -> dict:
    form_lemmas = defaultdict(set)
    for f, lemma, _, _ in forms:
        form_lemmas[f.lower()].add(lemma)

    def agrees(surface: str, lemma: str) -> bool:
        s = surface.lower()
        return s == lemma.lower() or lemma in form_lemmas.get(s, ())

    cands = defaultdict(list)  # (headword, block index) -> [(score, example)]
    stats = defaultdict(int)
    for r in read_jsonl(INTER / "tatoeba.jsonl.gz"):
        toks = r["toks"]
        children = defaultdict(list)
        for i, t in enumerate(toks):
            if t[5] != i:
                children[t[5]].append(i)
        vi_syl = vi_syllables(r["vi"])
        sc = score(r)
        seen = set()
        en = r["en"]
        explicit = {t[2].lower() for t in toks} & EXPLICIT
        for i, (a, b, lemma, upos, dep, head) in enumerate(toks):
            pos = UPOS.get(upos)
            if not pos:
                continue
            surface = en[a:b]
            if (a > 0 and en[a - 1] in "-‐") or (b < len(en) and en[b] in "-‐"):
                stats["part of hyphenated word"] += 1
                continue  # "Wi-Fi" is not an example of "fi"
            if explicit and lemma.lower() not in explicit:
                stats["explicit content"] += 1
                continue
            if surface[:1].isupper() and i > 0 and lemma[:1].islower():
                lemma = lemma[:1].upper() + lemma[1:]  # "Hungarian" mid-sentence -> the capitalised entry only
            spans = [[a, b]]
            hw = None
            if pos == "verb":
                prt = [j for j in children[i] if toks[j][4] == "prt"]
                if prt:
                    j = prt[0]
                    pv = f"{lemma} {r['en'][toks[j][0]:toks[j][1]].lower()}"
                    if pv in byword and agrees(surface, lemma):
                        hw, spans = pv, sorted([[a, b], [toks[j][0], toks[j][1]]])
                    else:
                        stats["particle verb without entry"] += 1
                        continue  # never illustrate the bare verb with a phrasal use
            if hw is None:
                hw = lemma if lemma in byword else None
                if hw is None and i == 0 and lemma[:1].isupper() and lemma.lower() in byword:
                    hw = lemma = lemma.lower()  # sentence-initial capital
                if hw is None or not agrees(surface, lemma):
                    stats["lemma not confirmed"] += 1
                    continue
            e = byword[hw]
            blocks = [k for k, blk in enumerate(e.get("pos") or []) if blk["pos"] == pos]
            if not blocks:
                stats["no block for POS"] += 1
                continue
            if len(blocks) > 1:
                k = pick_homograph(e, blocks, vi_syl)
                if k is None:
                    stats["homograph ambiguous"] += 1
                    continue
                blocks = [k]
            key = (hw, blocks[0])
            if key in seen:
                continue
            seen.add(key)
            cands[key].append((sc, r["en_id"], {"en": r["en"], "vi": r["vi"], "bold": spans,
                                                 "src": "tatoeba", "id": [r["en_id"], r["vi_id"]]}))
            stats["attached"] += 1

    n_blocks = 0
    words = set()
    for (hw, k), lst in cands.items():
        lst.sort(key=lambda x: (x[0], x[1]))
        chosen, starts = [], set()
        for _, _, ex in lst:
            start = " ".join(ex["en"].lower().split()[:3])
            if start in starts:
                continue  # avoid near-duplicates ("I want to …", "I want to …")
            starts.add(start)
            chosen.append(ex)
            if len(chosen) == MAX_PER_BLOCK:
                break
        byword[hw]["pos"][k]["examples_vi"] = chosen
        n_blocks += 1
        words.add(hw)
        if "tatoeba" not in byword[hw]["sources"]:
            byword[hw]["sources"] = sorted(byword[hw]["sources"] + ["tatoeba"])
    print(f"  tatoeba: {stats['attached']:,} attachments -> {n_blocks:,} POS blocks in {len(words):,} entries; "
          f"skipped: {dict((k, v) for k, v in stats.items() if k != 'attached')}", file=sys.stderr)
    return stats
