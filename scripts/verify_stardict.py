"""Verify a StarDict folder like a client would, and look words up.

    python scripts/verify_stardict.py dist/goldendict/EnVi-Full [word ...]
"""
from __future__ import annotations

import random
import struct
import sys
import zlib
from pathlib import Path

from stardict import sort_key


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
