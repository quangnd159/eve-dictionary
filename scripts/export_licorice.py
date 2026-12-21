"""Export EVE for Xteink's stock firmware (XTOS Licorice) on the X4 Pro, through its Dictionary mini app.

    python scripts/export_licorice.py   -> dist/stardict-licorice/EVE/   (StarDict, plain-text articles, see render_plain)

The app's converter turns a StarDict dictionary into ~200 KB text files and the app's folder holds 512 files, so the
whole dictionary has to stay near 80 MB of text (EVE-VA takes another ~70 files). What goes in:
  * every core and common word (tiers 1-2), and extended ones (tier 3) that have Vietnamese meanings or are met in
    text (zipf >= MIN_ZIPF_T3); English-only rarities stay in the other builds
  * one row per word: the app matches without case, so love's group (Love, LoVe) is one row, the variants below
    the main spelling when there is room
  * a word that is only an inflection or spelling of another (went, cats, colour) gets a short entry: what it is
    and the lemma's meaning in a line or two, not a copy of the lemma's article (the app has no links, but its
    suggestions are one tap away: typing "go" lists go)
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from collections import Counter
from functools import lru_cache

from common import DATASET, DIST
from render import (FORM_NEVER_TAGS, FORM_SKIP_TAGS, OLD_TAGS, SPELLING_TAGS, form_label, own_part, pure_form_lemma,
                    single_lemma)
from render_plain import MAX_CHARS, entry_lines, header, form_lines, size, stub_lines, to_html
from stardict import write_stardict
from export_stardict import DESCRIPTION

MIN_ZIPF_T3 = 2.0
# the app's title bar shows 16 bytes of the name and cuts by bytes (index.lua: short(dict.name, 16)), which splits a
# Vietnamese letter in "EVE - từ điển…"; this name fits whole
BOOKNAME = "EVE Anh-Việt"
SHARD_BYTES = 200 * 1024
FORM_BAD_TAGS = FORM_NEVER_TAGS | FORM_SKIP_TAGS | OLD_TAGS | {"misspelling", "nonstandard", "dialectal", "rare"}


def has_vi(e: dict) -> bool:
    return any(g["meanings"] for b in e.get("pos") or [] for g in b.get("vi") or []) or \
        any(s.get("vi") for b in e.get("pos") or [] for s in b.get("senses") or [])


def main(min_zipf: float = MIN_ZIPF_T3):
    con = sqlite3.connect(DATASET / "eve.sqlite")

    @lru_cache(maxsize=50000)
    def lookup(word):
        row = con.execute("SELECT data FROM entries WHERE headword=?", (word,)).fetchone()
        return json.loads(row[0]) if row else None

    kept: dict[str, float] = {}
    for w, tier, zipf, data in con.execute("SELECT headword, tier, zipf, data FROM entries"):
        if tier <= 2 or (zipf or 0) >= min_zipf or has_vi(json.loads(data)):
            kept[w] = zipf or 0

    # case groups: one row under the main spelling (merge.py orders each group)
    group: dict[str, list[str]] = {}
    in_group: set[str] = set()
    for w, data in con.execute("SELECT headword, data FROM entries WHERE data LIKE '%\"case_variants\"%'"):
        if w not in kept:
            continue
        ws = [v for v in [w, *json.loads(data)["case_variants"]] if v in kept]
        if len(ws) > 1:
            group[w] = ws[1:]
            in_group.update(ws[1:])

    rows: dict[str, list[str]] = {}
    steps, kinds = Counter(), Counter()
    for n, (w, data) in enumerate(con.execute("SELECT headword, data FROM entries")):
        if n % 100000 == 0 and n:
            print(f"  {n:,}", file=sys.stderr)
        if w not in kept or w in in_group:
            continue
        e = json.loads(data)
        lemma = pure_form_lemma(e, lookup) if e.get("form_of") else None
        if lemma and lemma in kept and lemma != w:
            lines = [x for x in header(e)[:1] if x.startswith(("/", "UK"))] + form_lines(e, lookup)
            if any(x.startswith("→") for x in lines):
                rows[w] = lines
                kinds["form entry"] += 1
                continue
        lemma = single_lemma(e, lookup) if e.get("form_of") else None
        if lemma and lemma in kept and lemma != w:
            e = own_part(e, lookup(lemma))  # taken: FVDP repeats take's meanings, which the pointer sums up
        lines, step = entry_lines(e, lookup, [v for v in (lookup(x) for x in group.get(w, [])) if v])
        if not any(x[:1] in "•“→" or x[:1].isdigit() or x.isupper() for x in lines[len(header(e)):]):
            continue  # no meaning to show
        rows[w] = lines
        steps[step] += 1
        kinds["entry"] += 1

    # inflections and spellings that are not entries themselves: a short pointer to the lemma
    have = {w.lower() for w in rows}
    best: dict[str, tuple[str, str]] = {}
    for form, lemma, tags, kind in con.execute("SELECT form, lemma, tags, kind FROM forms"):
        t = set(tags.split(","))
        if form.lower() in have or lemma not in rows or t & FORM_BAD_TAGS:
            continue
        if kind == "alt" and not t & SPELLING_TAGS:
            continue
        if form not in best or kept[lemma] > kept[best[form][0]]:
            best[form] = (lemma, tags)
    for form, (lemma, tags) in best.items():
        if form.lower() in have:
            continue  # Colour and colour: one row
        lem = lookup(lemma)
        rows[form] = stub_lines(form, lemma, form_label(tags), lem, lookup)
        have.add(form.lower())
        kinds["form stub"] += 1

    out = DIST / "stardict-licorice/EVE"
    for old in out.glob("eve.*"):
        old.unlink()
    stats = write_stardict(
        out, "eve", ((w, to_html(lines)) for w, lines in rows.items()),
        bookname=BOOKNAME, description=DESCRIPTION.format(date=time.strftime("%Y-%m-%d")),
        author="eve-dictionary (compiled from open sources)", compress=False,
    )
    text = sum(len(w.encode()) + 2 + len("\n".join(ls).encode()) for w, ls in rows.items())
    over = sum(1 for ls in rows.values() if size(ls) > MAX_CHARS)
    print(f"licorice: {stats} -> {out}", file=sys.stderr)
    print(f"  {dict(kinds)}; ladder steps {dict(sorted(steps.items()))}; over {MAX_CHARS} chars: {over}", file=sys.stderr)
    print(f"  ~{text / 1e6:.1f} MB of text, ~{text / SHARD_BYTES:.0f} shards of 200 KB", file=sys.stderr)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else MIN_ZIPF_T3)
