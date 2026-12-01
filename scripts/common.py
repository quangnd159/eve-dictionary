"""Shared paths and helpers for the envi-dictionary pipeline."""
from __future__ import annotations

import gzip
import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Iterable, Iterator

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources"
BUILD = ROOT / "build"
INTER = BUILD / "intermediate"
DATASET = ROOT / "dataset"
DIST = ROOT / "dist"

for _d in (BUILD, INTER, DATASET, DIST):
    _d.mkdir(parents=True, exist_ok=True)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def clean_space(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def read_jsonl(path: os.PathLike) -> Iterator[dict]:
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path: os.PathLike, rows: Iterable[dict]) -> int:
    n = 0
    tmp = Path(str(path) + ".tmp")
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(tmp, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")))
            f.write("\n")
            n += 1
    tmp.replace(path)
    return n


def dedupe(seq: Iterable, key=lambda x: x) -> list:
    seen, out = set(), []
    for x in seq:
        k = key(x)
        if k in seen:
            continue
        seen.add(k)
        out.append(x)
    return out


# Canonical part-of-speech labels used across the dataset.
POS_CANON = {
    "noun": "noun", "verb": "verb", "adj": "adjective", "adjective": "adjective",
    "adv": "adverb", "adverb": "adverb", "prep": "preposition", "preposition": "preposition",
    "conj": "conjunction", "conjunction": "conjunction", "pron": "pronoun", "pronoun": "pronoun",
    "det": "determiner", "determiner": "determiner", "article": "determiner",
    "intj": "interjection", "interjection": "interjection", "num": "numeral", "numeral": "numeral",
    "name": "proper noun", "proper noun": "proper noun", "phrase": "phrase", "prep_phrase": "phrase",
    "idiom": "phrase", "proverb": "phrase", "abbrev": "abbreviation", "abbreviation": "abbreviation",
    "initialism": "abbreviation", "acronym": "abbreviation", "symbol": "symbol",
    "prefix": "prefix", "suffix": "suffix", "affix": "affix", "infix": "affix",
    "interfix": "affix", "circumfix": "affix", "particle": "particle", "contraction": "contraction",
    "postp": "postposition", "punct": "symbol", "character": "symbol",
    "be-verb": "verb", "auxiliary verb": "verb", "modal verb": "verb", "modal": "verb",
    "auxiliary": "verb", "phrasal verb": "verb", "number": "numeral",
    "infinitive marker": "particle", "exclamation": "interjection",
}

# Vietnamese POS words used by FVDP and vi.wiktionary -> canonical label.
VI_POS = [
    ("ngoại động từ", "verb"), ("nội động từ", "verb"), ("động từ", "verb"),
    ("danh từ", "noun"), ("tính từ", "adjective"), ("phó từ", "adverb"), ("trạng từ", "adverb"),
    ("giới từ", "preposition"), ("liên từ", "conjunction"), ("đại từ", "pronoun"),
    ("thán từ", "interjection"), ("mạo từ", "determiner"), ("từ hạn định", "determiner"),
    ("số từ", "numeral"), ("viết tắt", "abbreviation"), ("thành ngữ", "phrase"),
    ("tiền tố", "prefix"), ("hậu tố", "suffix"), ("định ngữ", "adjective"),
    ("trợ động từ", "verb"),
]

VI_POS_LABEL = {
    "noun": "danh từ", "verb": "động từ", "adjective": "tính từ", "adverb": "phó từ",
    "preposition": "giới từ", "conjunction": "liên từ", "pronoun": "đại từ",
    "interjection": "thán từ", "determiner": "từ hạn định", "numeral": "số từ",
    "abbreviation": "viết tắt", "phrase": "cụm từ", "prefix": "tiền tố", "suffix": "hậu tố",
    "proper noun": "danh từ riêng", "symbol": "ký hiệu", "particle": "tiểu từ",
    "contraction": "dạng rút gọn", "affix": "phụ tố", "postposition": "hậu giới từ",
}


def canon_pos(p: str | None) -> str:
    if not p:
        return "other"
    return POS_CANON.get(p.strip().lower(), p.strip().lower())


def vi_pos_to_canon(label: str) -> str | None:
    lab = label.lower()
    best = None
    for vi, en in VI_POS:
        i = lab.find(vi)
        if i != -1 and (best is None or i < best[0]):
            best = (i, en)
    return best[1] if best else None
