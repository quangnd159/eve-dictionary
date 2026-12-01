"""Export the canonical dataset to StarDict.

    python scripts/export_stardict.py goldendict   -> dist/goldendict/EnVi-Full/
    python scripts/export_stardict.py crossink     -> dist/crossink/EnVi/
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from functools import lru_cache

from common import DATASET, DIST
from render import CROSSINK, GOLDENDICT, render
from stardict import write_stardict

DESCRIPTION = (
    "English–English–Vietnamese learner's dictionary: English definitions and examples (Wiktionary), "
    "Vietnamese meanings with bilingual examples, idioms and specialist terms (FVDP/OVDP, vi.wiktionary), "
    "UK/US IPA, CEFR levels (CEFR-J 1.5 + Octanove C1/C2), frequency bands (wordfreq).\n"
    "Licences: Wiktionary CC BY-SA 4.0/GFDL; FVDP GPL-2.0; Octanove CC BY-SA 4.0; CEFR-J free with citation "
    "(Tono Laboratory, TUFS). This compilation is distributed under GPL-2.0-or-later with CC BY-SA attribution. "
    "Built {date}."
)

TARGETS = {
    "goldendict": dict(profile=GOLDENDICT, max_tier=4, folder="goldendict/EnVi-Full", base="envi-full",
                       bookname="EnVi Full — Anh-Anh-Việt (Wiktionary + FVDP + CEFR)", compress=True,
                       use_syn=True, use_alias=False),
    "crossink": dict(profile=CROSSINK, max_tier=3, folder="crossink/EnVi", base="envi",
                     bookname="EnVi — Anh-Anh-Việt", compress=False, use_syn=False, use_alias=True),
}


def main(target: str):
    t = TARGETS[target]
    con = sqlite3.connect(DATASET / "envi.sqlite")

    @lru_cache(maxsize=50000)
    def lookup(word):
        row = con.execute("SELECT data FROM entries WHERE headword=?", (word,)).fetchone()
        return json.loads(row[0]) if row else None

    cur = con.cursor()
    kept = set(w for (w,) in con.execute("SELECT headword FROM entries WHERE tier<=?", (t["max_tier"],)))

    def articles():
        n = 0
        for w, data in cur.execute("SELECT headword, data FROM entries WHERE tier<=?", (t["max_tier"],)):
            e = json.loads(data)
            if e.get("phrases"):
                e["phrases"] = [x for x in e["phrases"] if x in kept]
            if e.get("form_of"):
                e["form_of"] = [fo for fo in e["form_of"] if fo["lemma"] in kept]
            html = render(e, t["profile"], lookup)
            n += 1
            if n % 100000 == 0:
                print(f"  {n:,}", file=sys.stderr)
            yield w, html

    zipf = dict(con.execute("SELECT headword, zipf FROM entries WHERE tier<=?", (t["max_tier"],)))
    best: dict[str, str] = {}
    for f, l in con.execute("SELECT form, lemma FROM forms"):
        if l in zipf and (f not in best or zipf[l] > zipf[best[f]]):
            best[f] = l  # one lemma per form: the most frequent
    pairs = list(best.items())
    out = DIST / t["folder"]
    for old in out.glob(f"{t['base']}.*"):
        old.unlink()
    stats = write_stardict(
        out, t["base"], articles(),
        synonyms=pairs if t["use_syn"] else (),
        aliases=pairs if t["use_alias"] else (),
        bookname=t["bookname"], description=DESCRIPTION.format(date=time.strftime("%Y-%m-%d")),
        author="envi-dictionary (compiled from open sources)", compress=t["compress"],
    )
    print(f"{target}: {stats} -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "goldendict")
