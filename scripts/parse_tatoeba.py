"""Tatoeba English–Vietnamese sentence pairs → build/intermediate/tatoeba.jsonl.gz

Only pairs that pass every quality gate are kept:
  * neither sentence carries a maintenance tag (@needs native check, @check translation, @change, …)
    or a content warning (vulgar, offensive, archaic, unnatural)
  * the Vietnamese sentence was written by a self-declared native Vietnamese speaker
  * the English sentence was written by a native or near-native English speaker (skill ≥ 4)
  * 3–20 English words, no line breaks

Each English sentence is analysed with spaCy's transformer pipeline (lemma, POS, dependency),
so merge.py can attach it to the right headword *and* part of speech ("I saw him" → see, verb;
"The plane took off" → take off).
"""
from __future__ import annotations

import bz2
import collections
import io
import re
import sys
import tarfile

from common import INTER, SOURCES, clean_space, nfc, write_jsonl

SRC = SOURCES / "tatoeba"
BAD_TAGS = {"vulgar", "vulgar (in parts)", "offensive", "archaic", "unnatural", "needs native check"}


def tsv_bz2(name):
    with bz2.open(SRC / name, "rt", encoding="utf-8") as f:
        for line in f:
            yield line.rstrip("\n").split("\t")


def tar_csv(name):
    with tarfile.open(SRC / name, "r:bz2") as t:
        member = next(m for m in t.getmembers() if m.isfile())
        for line in io.TextIOWrapper(t.extractfile(member), encoding="utf-8"):
            yield line.rstrip("\n").split("\t")


def main():
    skill = collections.defaultdict(dict)
    for p in tar_csv("user_languages.tar.bz2"):
        if len(p) >= 3 and p[1].isdigit():
            skill[p[0]][p[2]] = int(p[1])
    bad, ok = set(), set()
    for p in tar_csv("tags.tar.bz2"):
        if len(p) != 2:
            continue
        sid, tag = p
        if tag.startswith("@") or tag in BAD_TAGS:
            bad.add(sid)
        elif tag == "OK":
            ok.add(sid)

    vie = {r[0]: (nfc(r[2]), r[3]) for r in tsv_bz2("vie_sentences_detailed.tsv.bz2") if len(r) >= 4}
    links = [tuple(r) for r in tsv_bz2("vie-eng_links.tsv.bz2") if len(r) == 2]
    need = {e for _, e in links}
    eng = {r[0]: (nfc(r[2]), r[3]) for r in tsv_bz2("eng_sentences_detailed.tsv.bz2") if len(r) >= 4 and r[0] in need}

    stats = collections.Counter()
    by_en: dict[str, dict] = {}
    for vid, eid in links:
        stats["links"] += 1
        if vid not in vie or eid not in eng:
            stats["missing"] += 1
            continue
        (vi, vu), (en, eu) = vie[vid], eng[eid]
        if vid in bad or eid in bad:
            stats["tagged"] += 1
            continue
        if skill["vie"].get(vu) != 5 or skill["eng"].get(eu, -1) < 4:
            stats["writer"] += 1
            continue
        en, vi = clean_space(en), clean_space(vi)
        if not 3 <= len(en.split()) <= 20 or not vi:
            stats["length"] += 1
            continue
        cur = by_en.get(eid)
        # one Vietnamese translation per English sentence: prefer proofread (OK), then the oldest
        cand = dict(en=en, vi=vi, en_id=int(eid), vi_id=int(vid), en_user=eu, vi_user=vu,
                    ok=(eid in ok) + (vid in ok))
        if cur is None or (cand["ok"], -cand["vi_id"]) > (cur["ok"], -cur["vi_id"]):
            by_en[eid] = cand
    pairs = sorted(by_en.values(), key=lambda r: r["en_id"])
    print(f"tatoeba: {stats['links']:,} vi-en links; dropped tagged {stats['tagged']:,}, "
          f"writer {stats['writer']:,}, length {stats['length']:,}, missing {stats['missing']:,}; "
          f"kept {len(pairs):,} English sentences", file=sys.stderr)

    import spacy
    spacy.prefer_gpu()
    nlp = spacy.load("en_core_web_trf", disable=["ner"])
    for i, doc in enumerate(nlp.pipe((p["en"] for p in pairs), batch_size=128)):
        pairs[i]["toks"] = [[t.idx, t.idx + len(t.text), t.lemma_, t.pos_, t.dep_, t.head.i] for t in doc]
        if i and i % 2000 == 0:
            print(f"  parsed {i:,}", file=sys.stderr)
    n = write_jsonl(INTER / "tatoeba.jsonl.gz", pairs)
    print(f"tatoeba: {n:,} analysed pairs -> {INTER / 'tatoeba.jsonl.gz'}", file=sys.stderr)


if __name__ == "__main__":
    main()
