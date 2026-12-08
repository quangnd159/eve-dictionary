"""How often each multi-word headword is used (give up, look forward to), counted in the collocation corpora.

    python scripts/phrase_counts.py      -> build/intermediate/phrase_counts.json

wordfreq has no counts for phrases; merge.py used to fall back to the zipf of the rarest word, which put give up,
look after and set up in the extended tier with no Vietnamese. Here every phrase is counted with its inflected forms
(gave up, giving up), case-insensitively, as contiguous words (separated uses like "give it up" are not counted, so
the figures are a floor). A sample of single words is counted the same way, so merge.py can put the counts on
wordfreq's scale: the corpora are written text (Wikipedia, educational web pages), and the offset between the two
is measured, not assumed.
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
from collections import Counter
from multiprocessing import Pool

import pyarrow.parquet as pq
from wordfreq import zipf_frequency

from common import INTER, SOURCES, read_jsonl

CORPORA = sorted((SOURCES / "corpus").glob("*.parquet"))
TOKEN = re.compile(r"[a-z0-9]+(?:['’-][a-z0-9]+)*")
WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")
FORMS: dict = {}
FIRST: frozenset = frozenset()
CALIB: frozenset = frozenset()


def init(forms, first, calib):
    global FORMS, FIRST, CALIB
    FORMS, FIRST, CALIB = forms, first, calib


def count(job):
    path, rg = job
    c, total = Counter(), 0
    for text in pq.ParquetFile(path).read_row_group(rg, columns=["text"]).column("text").to_pylist():
        if not text:
            continue
        toks = TOKEN.findall(text.lower().replace("’", "'"))
        total += len(toks)
        n = len(toks)
        for i, t in enumerate(toks):
            if t in CALIB:
                c["\t" + t] += 1
            if t in FIRST:
                for k in (2, 3, 4):
                    if i + k > n:
                        break
                    head = FORMS.get(" ".join(toks[i:i + k]))
                    if head:
                        c[head] += 1
    c["\ttotal"] = total
    return c


def main():
    t0 = time.time()
    forms, single = {}, set()
    for r in read_jsonl(INTER / "wiktionary_en.jsonl.gz"):
        w = r["word"]
        parts = w.split(" ")
        if len(parts) == 1:
            if WORD.fullmatch(w) and w.islower():
                single.add(w)
            continue
        if not 2 <= len(parts) <= 4 or not all(WORD.fullmatch(p) for p in parts):
            continue
        for f in [w] + list(r.get("all_forms") or []):
            if len(f.split(" ")) == len(parts) and not f.startswith(("more ", "most ")):
                forms.setdefault(f.lower(), w)
    random.seed(7)
    calib = frozenset(random.sample(sorted(x for x in single if 3.0 <= zipf_frequency(x, "en") <= 6.0), 3000))
    first = frozenset(f.split(" ", 1)[0] for f in forms)
    print(f"  {len(set(forms.values())):,} phrases, {len(forms):,} spellings with forms; {len(calib)} words for "
          f"calibration", file=sys.stderr)
    jobs = [(p, i) for p in CORPORA for i in range(pq.ParquetFile(p).num_row_groups)]
    total = Counter()
    with Pool(initializer=init, initargs=(forms, first, calib)) as pool:
        for n, c in enumerate(pool.imap_unordered(count, jobs), 1):
            total.update(c)
            if n % 100 == 0:
                print(f"  {n}/{len(jobs)} row groups ({time.time() - t0:.0f}s)", file=sys.stderr)
    out = {"tokens": total.pop("\ttotal"),
           "calibration": {k[1:]: v for k, v in total.items() if k.startswith("\t")},
           "phrases": {k: v for k, v in total.most_common() if not k.startswith("\t")}}
    (INTER / "phrase_counts.json").write_text(json.dumps(out, ensure_ascii=False))
    print(f"phrase counts: {len(out['phrases']):,} phrases seen in {out['tokens']:,} tokens "
          f"({time.time() - t0:.0f}s)", file=sys.stderr)


if __name__ == "__main__":
    main()
