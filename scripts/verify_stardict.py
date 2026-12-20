"""Verify a StarDict folder like a client would, and look words up.

    python scripts/verify_stardict.py dist/stardict/EVE [word ...]
"""
from __future__ import annotations

import random
import re
import struct
import sys
import zlib
from pathlib import Path

from render import FREQ_WORD, LEAN, RICH, variant_heading
from stardict import sort_key

# main variant first, then the others in this order, all in one article (see merge.group_case_variants)
CASE_GROUPS = {"love": ["Love", "LoVe"], "may": ["May"], "mark": ["Mark"], "English": ["english"],
               "sawyer": ["Sawyer"], "god": ["God", "GOD"], "arts": ["ARTS", "Arts"]}
# text an article must contain: FVDP's lowercased "december" moved to December (merge.clean_fvdp); a heteronym
# shows each pronunciation (merge.build_entry)
MUST_CONTAIN = {"December": ["tháng mười hai"], "Monday": ["ngày thứ hai"], "CV": ["lý lịch"], "India": ["Ấn Độ"],
                "lead": ["/lɛd/", "/ˈliːd/"], "present": ["/ˈpɹɛz.ənt/", "/pɹɪˈzɛnt/"]}
# the AI learner layer (enrich_ai.py): present, above the full layer, always labelled AI; FVDP's garbled tails cut
# (kind: "... có lòng tốt xử lý, để gia công; mềm (quặng)"; mean: "tối tân" for tồi tàn)
LEARNER_WORDS = ["kind", "lead", "love", "December", "give up", "set", "take"]
LEARNER_HEAD = {"rich": "Nghĩa thông dụng", "lean": "NGHĨA THÔNG DỤNG"}
FULL_HEAD = {"rich": "Toàn bộ nghĩa", "lean": "TOÀN BỘ NGHĨA"}
AI_MARK = {"rich": ">AI</span>", "lean": "<i>(AI)</i>"}
MUST_NOT_CONTAIN = {"kind": ["gia công"], "mean": ["tối tân"]}
# wordfreq measured another token for these (a, the, like), or a spelling EVE lacks (laval: Laval), so they must
# show no frequency (merge.build_entry, merge.borrowed_frequency)
NO_BAND = ["the-", "A+", "-like", "laval"]
# Việt–Anh: the word a learner wants comes first, not a common word whose minor sense also fits (export_reverse.rank)
VA_FIRST = {"từ bỏ": "abandon", "lối sống": "lifestyle", "quyết định": "decide", "ngân hàng": "bank"}
VA_HEAD = re.compile(r'bword://([^"]+)"|<div><b>([^<]+)</b>')
BAND = re.compile(r'title="frequency band|(?:^|>|· )(?:' + "|".join(FREQ_WORD.values()) + r")</div>")


def check_case_groups(rows, read) -> list[str]:
    errors = []
    by_lower: dict[str, set] = {}
    for w, o, s in rows:
        by_lower.setdefault(w.lower(), set()).add((o, s))
    pos = {w: (o, s) for w, o, s in reversed(rows)}
    for main, variants in CASE_GROUPS.items():
        if len(by_lower.get(main.lower(), ())) != 1:
            errors.append(f"{main}: case variants open {len(by_lower.get(main.lower(), ()))} articles, not one")
            continue
        html = read(*pos[main]).decode("utf-8")
        p = next((p for p in (RICH, LEAN) if variant_heading(variants[0], p) in html), None)
        at = [html.find(variant_heading(v, p)) for v in variants] if p else [-1]
        if -1 in at or at != sorted(at) or variant_heading(main, p) in html:
            errors.append(f"{main}: not first, or {variants} missing or out of order")
        own = html.split("<div>→ <b>")[0]  # lite: arts also carries art's full article, with art's frequency
        if len(BAND.findall(own)) != 1:
            errors.append(f"{main}: frequency shown {len(BAND.findall(own))} times, not once")
    for w in NO_BAND:
        if w in pos and BAND.search(read(*pos[w]).decode("utf-8").split("<div>→ <b>")[0]):
            errors.append(f"{w}: shows a frequency wordfreq measured for another word")
    for w, texts in MUST_CONTAIN.items():
        html = read(*pos[w]).decode("utf-8") if w in pos else ""
        errors += [f"{w}: {t!r} missing" for t in texts if t not in html]
    for w, texts in MUST_NOT_CONTAIN.items():
        html = read(*pos[w]).decode("utf-8") if w in pos else ""
        errors += [f"{w}: {t!r} still shown" for t in texts if t in html]
    return errors


def check_va_order(rows, read) -> list[str]:
    errors = []
    pos = {w: (o, s) for w, o, s in rows}
    for key, want in VA_FIRST.items():
        m = VA_HEAD.search(read(*pos[key]).decode("utf-8")) if key in pos else None
        got = m and (m.group(1) or m.group(2))
        if got != want:
            errors.append(f"Việt–Anh {key!r}: first word is {got!r}, not {want!r}")
    return errors


def check_learner(rows, read) -> list[str]:
    errors = []
    pos = {w: (o, s) for w, o, s in reversed(rows)}
    for w in LEARNER_WORDS:
        html = read(*pos[w]).decode("utf-8") if w in pos else ""
        prof = next((k for k, h in LEARNER_HEAD.items() if h in html), None)
        if not prof:
            errors.append(f"{w}: no learner layer")
            continue
        at, full = html.find(LEARNER_HEAD[prof]), html.find(FULL_HEAD[prof])
        if full != -1 and not at < full:
            errors.append(f"{w}: learner layer is not above the full layer")
    for w, o, s in random.Random(2).sample(rows, min(20000, len(rows))):
        html = read(o, s).decode("utf-8")
        for k, h in LEARNER_HEAD.items():
            if h in html and AI_MARK[k] not in html[html.find(h):html.find(h) + 400]:
                errors.append(f"{w}: learner layer without its AI label")
    return errors[:20]


class DictZipReader:
    def __init__(self, path: Path):
        self.f = open(path, "rb")
        h = self.f.read(10)
        assert h[:3] == b"\x1f\x8b\x08", "not gzip"
        flg = h[3]
        assert flg & 0x04, "no FEXTRA: not dictzip"
        xlen = struct.unpack("<H", self.f.read(2))[0]
        extra = self.f.read(xlen)
        i, ra = 0, None
        while i < len(extra):
            si, ln = extra[i:i + 2], struct.unpack("<H", extra[i + 2:i + 4])[0]
            if si == b"RA":
                ra = extra[i + 4:i + 4 + ln]
            i += 4 + ln
        assert ra, "no RA subfield"
        ver, self.chlen, chcnt = struct.unpack("<HHH", ra[:6])
        sizes = struct.unpack(f"<{chcnt}H", ra[6:6 + 2 * chcnt])
        if flg & 0x08:
            while self.f.read(1) != b"\0":
                pass
        start = self.f.tell()
        self.offsets = []
        for s in sizes:
            self.offsets.append((start, s))
            start += s

    def read(self, off: int, size: int) -> bytes:
        out = bytearray()
        first, last = off // self.chlen, (off + size - 1) // self.chlen
        for c in range(first, last + 1):
            pos, ln = self.offsets[c]
            self.f.seek(pos)
            out += zlib.decompressobj(-15).decompress(self.f.read(ln))
        s = off - first * self.chlen
        return bytes(out[s:s + size])


def load(folder: Path):
    ifo = next(folder.glob("*.ifo"))
    base = ifo.with_suffix("")
    meta = dict(l.split("=", 1) for l in ifo.read_text("utf-8").splitlines()[1:] if "=" in l)
    idx = (base.with_suffix(".idx")).read_bytes()
    rows, i = [], 0
    while i < len(idx):
        j = idx.index(b"\0", i)
        o, s = struct.unpack(">II", idx[j + 1:j + 9])
        rows.append((idx[i:j].decode("utf-8"), o, s))
        i = j + 9
    syn = []
    sp = base.with_suffix(".syn")
    if sp.exists():
        b, i = sp.read_bytes(), 0
        while i < len(b):
            j = b.index(b"\0", i)
            syn.append((b[i:j].decode("utf-8"), struct.unpack(">I", b[j + 1:j + 5])[0]))
            i = j + 5
    dz = Path(str(base) + ".dict.dz")
    plain = Path(str(base) + ".dict")
    reader = (lambda o, s, f=open(plain, "rb"): (f.seek(o), f.read(s))[1]) if plain.exists() else DictZipReader(dz).read
    return meta, rows, syn, reader


def main(folder: str, words: list[str]):
    meta, rows, syn, read = load(Path(folder))
    errors = []
    if int(meta["wordcount"]) != len(rows):
        errors.append(f"wordcount {meta['wordcount']} != {len(rows)}")
    if int(meta["idxfilesize"]) != sum(len(w.encode()) + 9 for w, _, _ in rows):
        errors.append("idxfilesize mismatch")
    keys = [sort_key(w) for w, _, _ in rows]
    if keys != sorted(keys):
        errors.append("idx not in StarDict order")
    if syn:
        if int(meta.get("synwordcount", -1)) != len(syn):
            errors.append("synwordcount mismatch")
        if any(i >= len(rows) for _, i in syn):
            errors.append("syn ordinal out of range")
        sk = [sort_key(w) for w, _ in syn]
        if sk != sorted(sk):
            errors.append("syn not sorted")
    for w, o, s in random.Random(1).sample(rows, min(3000, len(rows))):
        html = read(o, s).decode("utf-8")
        if not html or "<" not in html:
            errors.append(f"bad article for {w!r}")
            break
    if "Anh Anh" in meta["bookname"]:  # the English–Vietnamese dictionary, not the Việt–Anh index
        errors += check_case_groups(rows, read)
        errors += check_learner(rows, read)
    else:
        errors += check_va_order(rows, read)
    print(f"{meta['bookname']}: {len(rows):,} idx rows, {len(syn):,} syn; {'OK' if not errors else errors}")
    pos = {w: (o, s) for w, o, s in reversed(rows)}
    synmap = {a: rows[i][0] for a, i in syn}
    for w in words:
        if w in pos:
            print(f"\n=== {w} ===\n" + read(*pos[w]).decode("utf-8"))
        elif w in synmap:
            print(f"\n=== {w} (syn → {synmap[w]}) ===")
        else:
            print(f"\n=== {w}: not found ===")
    return not errors


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2:]) else 1)
