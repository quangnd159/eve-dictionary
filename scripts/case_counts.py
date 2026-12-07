"""Count how often each spelling of a word is used mid-sentence, case-sensitively (Japan vs japan).

    python scripts/case_counts.py      -> build/intermediate/case_counts.json  {spelling: count}

wordfreq ignores case, so it cannot tell the country Japan from japan (lacquer), or May from may. The corpora used
for collocations can: a word is counted only after a lowercase letter or comma and one space, where nothing forces a
capital ("visited Japan", "a japan finish"). Only single words whose lowercase form has a capitalised spelling in the
sources are counted.
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from multiprocessing import Pool

import pyarrow.parquet as pq

from common import INTER, SOURCES, read_jsonl

CORPORA = sorted((SOURCES / "corpus").glob("*.parquet"))
MID = re.compile(r"[a-z,;] ([A-Za-z]+(?:[-'][A-Za-z]+)*)")
TARGETS: frozenset = frozenset()


def init(targets):
    global TARGETS
    TARGETS = targets


def count(job):
    path, rg = job
    c = Counter()
    for text in pq.ParquetFile(path).read_row_group(rg, columns=["text"]).column("text").to_pylist():
        if text:
            c.update(t for t in MID.findall(text) if t.lower() in TARGETS)
    return c


def headwords():
    for name in ("wiktionary_en", "fvdp", "wiktionary_vi"):
        for r in read_jsonl(INTER / f"{name}.jsonl.gz"):
            yield r["word"]


def main():
    t0 = time.time()
    targets = frozenset(w.lower() for w in headwords() if w != w.lower() and re.fullmatch(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", w))
    print(f"  {len(targets):,} words with a capitalised spelling", file=sys.stderr)
    jobs = [(p, i) for p in CORPORA for i in range(pq.ParquetFile(p).num_row_groups)]
    total = Counter()
    with Pool(initializer=init, initargs=(targets,)) as pool:
        for n, c in enumerate(pool.imap_unordered(count, jobs), 1):
            total.update(c)
            if n % 50 == 0:
                print(f"  {n}/{len(jobs)} row groups ({time.time() - t0:.0f}s)", file=sys.stderr)
    out = INTER / "case_counts.json"
    out.write_text(json.dumps(dict(total.most_common()), ensure_ascii=False))
    print(f"case counts: {len(total):,} spellings from {len(jobs)} row groups -> {out} ({time.time() - t0:.0f}s)",
          file=sys.stderr)


if __name__ == "__main__":
    main()
