"""Vietnamese → English: look up "lối sống" and find lifestyle.

    python scripts/export_reverse.py stardict        -> dist/stardict/EVE-VA/       (rich HTML, dictzip)
    python scripts/export_reverse.py stardict-lite   -> dist/stardict-lite/EVE-VA/  (CrossInk markup, plain .dict)
    python scripts/export_reverse.py stardict-licorice -> dist/stardict-licorice/EVE-VA/  (Xteink Dictionary app:
                                                        whole words up to 1,500 characters of text, see render_plain)

Keys are the Vietnamese equivalents of two sources, both short terms rather than explanations:
  - the learner layer (AI): each sense's "vi", split at ";", with hints in parentheses left out of the key
    ("chuột (máy tính)" is found under "chuột"); shown with the AI label;
  - Wiktionary's translation tables, aligned to a sense by merge.py (human-written).
FVDP's meanings are not keys: they are explanations ("cái đại khái giống như, cái gần giống"), not equivalents.

An article lists the English words for its key, core words first (CEFR level, then frequency), each with its part of
speech, level, the English definition of that sense and its whole Vietnamese line.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from collections import defaultdict

from common import DATASET, DIST, VI_POS_LABEL
from render import ACCENT, LINK, MUTED, VI, ai_pill, badge, esc, sp
from render_plain import MAX_CHARS
from stardict import write_stardict

MAX_WORDS = 20
CEFR_RANK = {"A1": 0, "A2": 1, "B1": 2, "B2": 3, "C1": 4, "C2": 5}
VI_LETTER = re.compile(r"[a-zA-ZđĐÀ-ỹ]")

DESCRIPTION = (
    "Vietnamese–English index of EVE: look up a Vietnamese word and find the English words for it, with their "
    "CEFR level and meaning. Built from EVE's learner layer (AI-written by Claude, labelled AI) and Wiktionary "
    "translation tables (CC BY-SA 4.0). Built {date}."
)
TARGETS = {
    "stardict": dict(rich=True, folder="stardict/EVE-VA", compress=True),
    "stardict-lite": dict(rich=False, folder="stardict-lite/EVE-VA", compress=False),
    "stardict-licorice": dict(rich=False, folder="stardict-licorice/EVE-VA", compress=False, budget=MAX_CHARS,
                              bookname="EVE Việt-Anh"),  # whole in the app's 16-byte title bar (export_licorice)
}


def keys(vi: str) -> list[str]:
    """'(đáp lại) theo cách tương tự; ăn miếng trả miếng' -> ['theo cách tương tự', 'ăn miếng trả miếng']."""
    out = []
    for part in vi.split(";"):
        k = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", part)).strip(" ,.")
        if not k or "…" in k or "..." in k or len(k) > 40 or not VI_LETTER.search(k):
            continue
        out.append(k[0].lower() + k[1:] if k[1:2].islower() or len(k) == 1 else k)
    return out


def collect(con) -> dict:
    """key -> {english headword: line}; a line = (rank, headword, pos, cefr, definition, vi, is_ai)."""
    index: dict[str, dict] = defaultdict(dict)
    for w, tier, cefr, zipf, data in con.execute("SELECT headword, tier, cefr, zipf, data FROM entries WHERE tier <= 2"):
        e = json.loads(data)
        if e.get("variant_of"):
            continue
        by_pos = (e.get("cefr") or {}).get("by_pos") or {}

        def rank(pos, nth_key=0, nth_sense=0):
            # words a learner knows first (A1–B2, or as common without a level: give up), then advanced ones, then
            # the rest; within each band, how well the key fits: "từ bỏ" is the first equivalent of abandon's sense,
            # but only the second of bin's, a minor one; then level and frequency
            lvl = by_pos.get(pos) or cefr
            z = zipf or 0
            band = 0 if CEFR_RANK.get(lvl, 6) <= 3 or (not lvl and z >= 4) else 1 if lvl or z >= 3 else 2
            return (band, nth_key > 0, nth_sense > 0, CEFR_RANK.get(lvl, 6), tier, -z)

        def add(k, line):
            if w not in index[k] or line < index[k][w]:  # a word keeps the sense the key fits best
                index[k][w] = line
        for si, s in enumerate(e.get("learner") or []):
            for ki, k in enumerate(keys(s["vi"])):
                add(k, (rank(s["pos"], ki, si), w, s["pos"], by_pos.get(s["pos"]) or cefr, s["def"], s["vi"], True))
        if e.get("learner"):
            continue  # its learner senses already say it better than the translation tables
        for b in e.get("pos") or []:
            for s in b["senses"]:
                if "obsolete" in (s.get("tags") or []) or "archaic" in (s.get("tags") or []):
                    continue
                for v in s.get("vi") or []:
                    if len(v) > 40 or "," in v:
                        continue  # an FVDP meaning moved onto the sense, not a translation-table term
                    for k in keys(v):
                        add(k, (rank(b["pos"]), w, b["pos"], b.get("cefr") or cefr, s["gloss"],
                                                "; ".join(x for x in s["vi"] if len(x) <= 40)[:120], False))
    return index


def article(key: str, lines: list, rich: bool, budget: int | None = None) -> str:
    lines = sorted(lines)[:MAX_WORDS]
    out, used = [], -1
    for n, (_, w, pos, lvl, en, vi, ai) in enumerate(lines):
        if budget:
            # the Licorice converter cuts an article's text at the budget: keep whole words, then say what is left
            text = len(f"{w} {pos}" + (f" · {lvl}" if lvl else "") + (" (AI)" if ai else "")) + len(vi) + len(en) + 3
            left = len(lines) - n
            if used + text + (len(f"+{left - 1} more") + 1 if left > 1 else 0) > budget:
                out.append(f"<div>+{left} more</div>")
                break
            used += text
        if rich:
            head = f'<a href="bword://{esc(w)}" style="color:{LINK};text-decoration:none;font-weight:700">{esc(w)}</a>'
            head += " " + sp(esc(pos), f"color:{ACCENT};font-style:italic;font-size:.92em")
            if lvl:
                head += " " + badge(lvl)
            if ai:
                head += " " + ai_pill()
            body = sp(esc(vi), f"color:{VI}") + f'<div style="color:{MUTED};font-size:.94em">{esc(en)}</div>'
            out.append(f'<div style="margin:.15em 0 .5em">{head}<div>{body}</div></div>')
        else:
            head = f"<b>{esc(w)}</b> <i>{esc(pos)}</i>" + (f" · <b>{lvl}</b>" if lvl else "") + (" <i>(AI)</i>" if ai else "")
            out.append(f"<div>{head}</div><blockquote>{esc(vi)}</blockquote><blockquote><i>{esc(en)}</i></blockquote>")
    return f'<div style="line-height:1.5">{"".join(out)}</div>' if rich else "".join(out)


def main(target: str):
    t = TARGETS[target]
    con = sqlite3.connect(DATASET / "eve.sqlite")
    index = collect(con)
    if t.get("budget"):
        # the Xteink app matches without case: "miền Nam" and "miền nam" become one key, the spelling with fewer
        # capitals ("Việt Nam", alone, stays as it is)
        merged: dict[str, dict] = {}
        first: dict[str, str] = {}
        for k in sorted(index, key=lambda k: (k.lower(), sum(c.isupper() for c in k), k)):
            into = merged.setdefault(first.setdefault(k.lower(), k), {})
            for w, line in index[k].items():
                if w not in into or line < into[w]:
                    into[w] = line
        index = merged
    out = DIST / t["folder"]
    for old in out.glob("eve-va.*"):
        old.unlink()
    arts = ((k, article(k, list(v.values()), t["rich"], t.get("budget"))) for k, v in sorted(index.items()))
    stats = write_stardict(out, "eve-va", arts, bookname=t.get("bookname", "EVE - từ điển Việt Anh"),
                           description=DESCRIPTION.format(date=time.strftime("%Y-%m-%d")),
                           author="eve-dictionary (compiled from open sources)", compress=t["compress"])
    n_ai = sum(1 for v in index.values() if any(x[6] for x in v.values()))
    print(f"{target} Việt–Anh: {stats}; {n_ai:,} keys from the learner layer -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stardict")
