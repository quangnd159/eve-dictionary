"""Parse the OVDP/FVDP English-Vietnamese StarDict (GPLv2) into structured JSONL.

Markup of the source definitions:
    @headword /ipa/          header
    *  danh từ               part of speech (Vietnamese label)
    - meaning                Vietnamese meaning
    =english example+ vietnamese translation
    !idiom                   idiom / set phrase (followed by - meanings)
    @Chuyên ngành kinh tế    specialist section (kinh tế | kỹ thuật)
    @Lĩnh vực: xây dựng      specialist sub-field
    -term                    specialist Vietnamese term
"""
from __future__ import annotations

import gzip
import re
import struct
import sys
import unicodedata

from common import INTER, SOURCES, clean_space, dedupe, nfc, vi_pos_to_canon, write_jsonl

SRC = SOURCES / "fvdp" / "AnhViet" / "stardict_en_vi"
BAD_CHARS = set("ÌÏÐÑÖ×ØÛÜÞßæçëîïðñöøûüþÿẲẴẶẰ")  # never used in Vietnamese glosses


def read_stardict(folder):
    idx = (folder / "en_vi.idx").read_bytes()
    data = gzip.open(folder / "en_vi.dict.dz").read()
    i = 0
    while i < len(idx):
        j = idx.index(b"\0", i)
        word = idx[i:j].decode("utf-8")
        off, size = struct.unpack(">II", idx[j + 1 : j + 9])
        i = j + 9
        yield word, data[off : off + size].decode("utf-8", "replace")


def looks_corrupt(s: str) -> bool:
    if "�" in s:
        return True
    if any(unicodedata.combining(c) for c in s):
        return True
    if any(c in BAD_CHARS for c in s):
        return True
    if re.search(r"[A-Za-zÀ-ỹ]\d[A-Za-zÀ-ỹ]", s):
        return True
    return False


def clean_vi(s: str) -> str:
    s = clean_space(nfc(s))
    s = re.sub(r"\(từ Mỹ,\s*nghĩa Mỹ\)", "(Mỹ)", s)
    s = re.sub(r"\(từ cổ,\s*nghĩa cổ\)", "(cổ)", s)
    s = re.sub(r"\(từ hiếm,\s*nghĩa hiếm\)", "(hiếm)", s)
    s = re.sub(r"\(địa lý,\s*d?địa chất\)", "(địa lý, địa chất)", s)
    s = re.sub(r"\(thần thoại,\s*thần học\)", "(thần thoại, thần học)", s)
    s = s.replace("(thể dục,thể thao)", "(thể thao)").replace("(th ca)", "(thơ ca)")
    s = re.sub(r"^bộm\s+(\([^()]*\)\s*)*", "", s, flags=re.I)  # stray token in the source's "abandon" entry
    # collapse repeated parentheticals: "(nhiếp ảnh) (nhiếp ảnh)"
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"(\([^()]+\))\s*\1", r"\1", s)
    s = re.sub(r"\s+([,;.])", r"\1", s)
    return s.strip(" ;,")


def norm_ipa(s: str) -> str:
    s = s.strip().strip("/[]").strip()
    s = s.replace("'", "ˈ").replace(",", "ˌ").replace(":", "ː").replace("ɳ", "ŋ")
    return f"/{s}/" if s else ""


def parse_entry(word: str, text: str) -> dict | None:
    rec = {"word": nfc(word.strip()), "ipa": None, "groups": [], "idioms": [], "specialist": [], "see": []}
    group = None
    target = None  # list of meanings currently being filled
    domain = field = None
    last_meaning = None
    in_idiom = None

    def new_group(label):
        nonlocal group
        group = {"pos_vi": label, "pos": vi_pos_to_canon(label) if label else None, "meanings": []}
        rec["groups"].append(group)
        return group

    for raw in text.split("\n"):
        line = raw.strip().lstrip("﻿")
        if not line:
            continue
        tag, body = line[0], line[1:].strip()
        if tag == "@":
            if body.startswith("Chuyên ngành"):
                domain = clean_space(body.replace("Chuyên ngành", ""))
                field = None
                continue
            if body.startswith("Lĩnh vực:"):
                field = clean_space(body.split(":", 1)[1])
                continue
            # header line: "@word /ipa/"
            m = re.match(r"^(.*?)\s*(/[^/]+/|\[[^\]]+\])\s*$", body)
            if m and rec["ipa"] is None:
                rec["ipa"] = norm_ipa(m.group(2))
            continue
        if domain is not None:
            # inside a specialist section: '-term'
            if tag == "-" and body and not looks_corrupt(body):
                term = clean_vi(body)
                if term:
                    key = field or domain
                    sec = next((s for s in rec["specialist"] if s["field"] == key), None)
                    if sec is None:
                        sec = {"domain": domain, "field": key, "terms": []}
                        rec["specialist"].append(sec)
                    sec["terms"].append(term)
            continue
        if tag == "*":
            label = clean_space(body)
            new_group(label)
            in_idiom = None
            continue
        if tag == "!":
            if looks_corrupt(body):
                in_idiom = None
                continue
            in_idiom = {"phrase": clean_space(body), "meanings": []}
            rec["idioms"].append(in_idiom)
            continue
        if tag == "-" or tag == "(":
            body = line[1:].strip() if tag == "-" else line
            if not body or looks_corrupt(body):
                last_meaning = None
                continue
            m = {"vi": clean_vi(body), "examples": []}
            if not m["vi"]:
                continue
            if in_idiom is not None:
                in_idiom["meanings"].append(m)
            else:
                if group is None:
                    new_group(None)
                group["meanings"].append(m)
            last_meaning = m
            continue
        if tag == "=":
            if looks_corrupt(body) or last_meaning is None:
                continue
            en, _, vi = body.partition("+")
            ex = {"en": clean_space(en)}
            if vi.strip():
                ex["vi"] = clean_vi(vi)
            if ex["en"]:
                last_meaning["examples"].append(ex)
            continue
        if tag == "+" or line.startswith("Xem"):
            rec["see"].append(clean_space(line.lstrip("+ ")))
            continue
        # anything else: wrapped/corrupt fragments -> drop
    for g in rec["groups"]:
        g["meanings"] = dedupe(g["meanings"], key=lambda m: m["vi"])
    rec["groups"] = [g for g in rec["groups"] if g["meanings"]]
    rec["idioms"] = [i for i in rec["idioms"] if i["meanings"]]
    for s in rec["specialist"]:
        s["terms"] = dedupe(s["terms"])
    if not (rec["groups"] or rec["idioms"] or rec["specialist"]):
        return None
    if not rec["see"]:
        del rec["see"]
    return rec


def merge(a: dict, b: dict) -> dict:
    a["ipa"] = a["ipa"] or b["ipa"]
    for k in ("groups", "idioms", "specialist", "see"):
        if b.get(k):
            a.setdefault(k, []).extend(b[k])
    return a


def main():
    out = INTER / "fvdp.jsonl.gz"
    merged: dict[str, dict] = {}
    for w, t in read_stardict(SRC):
        if w.startswith("00-database"):
            continue
        r = parse_entry(w, t)
        if r:
            merged[r["word"]] = merge(merged[r["word"]], r) if r["word"] in merged else r
    n = write_jsonl(out, merged.values())
    print(f"fvdp: {n} entries -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
