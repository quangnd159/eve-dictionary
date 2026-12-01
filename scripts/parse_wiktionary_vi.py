"""English entries from the Vietnamese Wiktionary (Wiktextract vi edition, CC BY-SA 4.0).

Used as a fallback source of Vietnamese meanings when FVDP lacks a word or a part of speech.
"""
from __future__ import annotations

import re
import sys

from common import INTER, SOURCES, canon_pos, clean_space, dedupe, nfc, read_jsonl, write_jsonl
from parse_fvdp import clean_vi

SRC = SOURCES / "kaikki-vi" / "raw-wiktextract-data.jsonl.gz"


def clean_gloss(g: str) -> str:
    g = clean_space(nfc(g)).rstrip(".")
    # strip a leading inline POS note such as "(ngoại động từ)"
    g = re.sub(r"^\((?:ngoại |nội )?động từ\)\s*", "", g)
    # sentence case -> dictionary style, but keep proper names ("Việt Nam", "Hà Nội")
    if g[:1].isupper() and not g[1:2].isupper() and not re.match(r"^\S+\s+[A-ZĐÀ-Ỹ]", g):
        g = g[:1].lower() + g[1:]
    return clean_vi(g)


def rows():
    for r in read_jsonl(SRC):
        if r.get("lang_code") != "en" or not r.get("word"):
            continue
        meanings = []
        for s in r.get("senses") or []:
            gl = s.get("glosses") or []
            if not gl:
                continue
            m = {"vi": clean_gloss(gl[-1])}
            exs = []
            for e in s.get("examples") or []:
                if e.get("text"):
                    ex = {"en": clean_space(e["text"])}
                    if e.get("translation"):
                        ex["vi"] = clean_space(e["translation"])
                    exs.append(ex)
            if exs:
                m["examples"] = exs[:3]
            if m["vi"]:
                meanings.append(m)
        if not meanings:
            continue
        yield {
            "word": nfc(r["word"]),
            "pos": canon_pos(r.get("pos")),
            "pos_vi": (r.get("pos_title") or "").lower() or None,
            "meanings": dedupe(meanings, key=lambda m: m["vi"]),
            "ipa": dedupe(s["ipa"] for s in r.get("sounds") or [] if s.get("ipa"))[:2],
        }


def main():
    n = write_jsonl(INTER / "wiktionary_vi.jsonl.gz", rows())
    print(f"wiktionary_vi: {n:,} English entries", file=sys.stderr)


if __name__ == "__main__":
    main()
