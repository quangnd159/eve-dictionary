"""Export the canonical dataset to StarDict.

    python scripts/export_stardict.py stardict        -> dist/stardict/EVE/       (full: dictzip, .syn, rich HTML)
    python scripts/export_stardict.py stardict-lite   -> dist/stardict-lite/EVE/  (uncompressed, plain HTML, tiers 1-3)
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from functools import lru_cache

from common import DATASET, DIST
from render import LEAN, RICH, esc, own_part, pure_form_lemma, render, render_lean, single_lemma, variant_heading
from stardict import write_stardict

DESCRIPTION = (
    "English–English–Vietnamese learner's dictionary: English definitions and examples (Wiktionary), "
    "Vietnamese meanings with bilingual examples, idioms (FVDP/OVDP, vi.wiktionary), "
    "UK/US IPA, CEFR levels (CEFR-J 1.5 + Octanove C1/C2), frequency bands (wordfreq).\n"
    "Core words and phrases open with a learner section (Nghĩa thông dụng) written by AI (Claude Opus 5.5) from "
    "Wiktionary and FVDP and labelled AI: the senses learners need in order of use, plain-English definitions, "
    "Vietnamese equivalents and examples. Everything else comes from the sources as they are.\n"
    "Licences: Wiktionary CC BY-SA 4.0/GFDL; FVDP GPL-2.0; Octanove CC BY-SA 4.0; CEFR-J free with citation "
    "(Tono Laboratory, TUFS). This compilation is distributed under GPL-2.0-or-later with CC BY-SA attribution. "
    "Built {date}."
)

TARGETS = {
    "stardict": dict(profile=RICH, max_tier=3, folder="stardict/EVE", base="eve",
                       bookname="EVE - từ điển Anh Anh Việt", compress=True,
                       use_syn=True, use_alias=False),
    "stardict-lite": dict(profile=LEAN, max_tier=3, folder="stardict-lite/EVE", base="eve",
                     bookname="EVE - từ điển Anh Anh Việt", compress=False, use_syn=False, use_alias=True),
}


def main(target: str):
    t = TARGETS[target]
    con = sqlite3.connect(DATASET / "eve.sqlite")

    @lru_cache(maxsize=50000)
    def lookup(word):
        row = con.execute("SELECT data FROM entries WHERE headword=?", (word,)).fetchone()
        return json.loads(row[0]) if row else None

    cur = con.cursor()
    kept = set(w for (w,) in con.execute("SELECT headword FROM entries WHERE tier<=?", (t["max_tier"],)))

    zipf = dict(con.execute("SELECT headword, zipf FROM entries WHERE tier<=?", (t["max_tier"],)))
    best: dict[str, str] = {}
    for f, l in con.execute("SELECT form, lemma FROM forms"):
        if l in zipf and (f not in best or zipf[l] > zipf[best[f]]):
            best[f] = l  # one lemma per form: the most frequent
    # lite: an entry that is only an inflection (cats, went) opens its lemma's full article instead of a stub,
    # because CrossInk cannot follow links
    pure: dict[str, str] = {}
    if t["use_alias"]:
        for w, data in con.execute("SELECT headword, data FROM entries WHERE tier<=? AND data LIKE '%\"form_of\"%'",
                                   (t["max_tier"],)):
            lemma = pure_form_lemma(json.loads(data), lookup)
            if lemma in kept and lemma != w:
                pure[w] = lemma
        best.update(pure)
        print(f"  {len(pure):,} inflection-only entries open their lemma article", file=sys.stderr)

    # love, Love and LoVe are separate entries, but readers look words up without case and show every match
    # in .idx order, where LoVe sorts first. Each group becomes one article under its main variant, with the
    # others below it; the other spellings are .idx rows pointing at the same article.
    # merge.py orders each group (case_variants on the main entry); inflection-only entries already open
    # their lemma, so they leave the group
    order: dict[str, list[str]] = {}
    main_of: dict[str, str] = {}
    for w, data in con.execute("SELECT headword, data FROM entries WHERE tier<=? AND data LIKE '%\"case_variants\"%'",
                               (t["max_tier"],)):
        ws = [v for v in [w, *json.loads(data)["case_variants"]] if v in kept and v not in pure]
        if len(ws) > 1:
            order[ws[0]] = ws
            main_of.update((v, ws[0]) for v in ws[1:])
    print(f"  {len(order):,} case-variant groups share one article", file=sys.stderr)
    best = {f: main_of.get(l, l) for f, l in best.items()}
    targets = set(best.values()) if t["use_alias"] else set()

    def prepared(e):
        e = dict(e)
        if e.get("phrases"):
            e["phrases"] = [x for x in e["phrases"] if x in kept]
        if e.get("form_of"):
            e["form_of"] = [fo for fo in e["form_of"] if fo["lemma"] in kept]
        return e

    def lead(w):
        return f"<div>→ <b>{esc(w)}</b></div>"

    @lru_cache(maxsize=20000)
    def lemma_html(w):
        return render(prepared(lookup(w)), t["profile"], lookup)

    def entry_html(w, e):
        """(html, carries its lemma's article) or None when the lite build has nothing to show."""
        lemma = single_lemma(e, lookup) if t["use_alias"] and e.get("form_of") else None
        if lemma in kept and lemma != w:
            # lite: an inflection with meanings of its own (taken, disgusting): its own senses, then the
            # lemma's full article, since the reader cannot follow a link to it
            lemma = main_of.get(lemma, lemma)
            own = own_part(e, lookup(lemma))
            return render_lean(own, t["profile"], lookup, digest=False) + lead(lemma) + lemma_html(lemma), 1
        html = render(e, t["profile"], lookup)
        if t["use_alias"] and "<u>" not in html and "→" not in html:
            return None  # nothing left to show on the e-reader (no meaning, no pointer): leave it out
        return html, 0

    def articles():
        n = n_full = 0
        for w, data in cur.execute("SELECT headword, data FROM entries WHERE tier<=?", (t["max_tier"],)):
            if w in pure or w in main_of:
                continue
            parts = []
            for v in order.get(w, [w]):
                e = prepared(json.loads(data) if v == w else lookup(v))
                got = entry_html(v, e)
                if got is None:
                    continue
                html, full = got
                n_full += full
                parts.append(html if v == w else variant_heading(v, t["profile"]) + html)
            if not parts:
                continue
            n += 1
            if n % 100000 == 0:
                print(f"  {n:,}", file=sys.stderr)
            yield w, "".join(parts), (lead(w) if w in targets else "")
        if t["use_alias"]:
            print(f"  {n_full:,} inflections with senses of their own also carry their lemma's article", file=sys.stderr)

    pairs = list(best.items())
    out = DIST / t["folder"]
    for old in out.glob(f"{t['base']}.*"):
        old.unlink()
    stats = write_stardict(
        out, t["base"], articles(),
        synonyms=pairs if t["use_syn"] else (),
        aliases=pairs if t["use_alias"] else (),
        variants=list(main_of.items()),
        bookname=t["bookname"], description=DESCRIPTION.format(date=time.strftime("%Y-%m-%d")),
        author="eve-dictionary (compiled from open sources)", compress=t["compress"],
    )
    print(f"{target}: {stats} -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stardict")
