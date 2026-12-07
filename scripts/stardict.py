"""Minimal StarDict writer (.ifo, .idx, .dict[.dz], .syn) with a pure-Python dictzip encoder."""
from __future__ import annotations

import struct
import time
import zlib
from pathlib import Path


def sort_key(word: str):
    # StarDict order: g_ascii_strcasecmp, then strcmp, on UTF-8 bytes
    b = word.encode("utf-8")
    return (b.lower(), b)


def write_dictzip(raw: bytes, path: Path, chunk: int = 58315) -> None:
    """Write gzip data with the dictzip 'RA' random-access extra field."""
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    blocks = []
    for i in range(0, len(raw), chunk):
        blocks.append(comp.compress(raw[i : i + chunk]) + comp.flush(zlib.Z_FULL_FLUSH))
    tail = comp.flush(zlib.Z_FINISH)
    if blocks:
        blocks[-1] += tail
    else:
        blocks = [tail]
    sizes = [len(b) for b in blocks]
    if any(s > 0xFFFF for s in sizes):
        raise ValueError("dictzip chunk compressed larger than 64 KiB")
    ra = struct.pack("<HHH", 1, chunk, len(sizes)) + b"".join(struct.pack("<H", s) for s in sizes)
    extra = b"RA" + struct.pack("<H", len(ra)) + ra
    header = b"\x1f\x8b\x08" + bytes([0x04 | 0x08]) + struct.pack("<I", int(time.time())) + b"\x02\x03"
    header += struct.pack("<H", len(extra)) + extra + path.name.removesuffix(".dz").encode() + b"\0"
    with open(path, "wb") as f:
        f.write(header)
        for b in blocks:
            f.write(b)
        f.write(struct.pack("<II", zlib.crc32(raw) & 0xFFFFFFFF, len(raw) & 0xFFFFFFFF))


def write_stardict(out_dir: Path, basename: str, articles, synonyms=(), aliases=(), variants=(), *,
                   bookname: str, description: str, author: str = "", website: str = "",
                   compress: bool = True) -> dict:
    """articles: iterable of (headword, html) or (headword, html, lead). synonyms: (alt, headword) -> .syn.
    aliases: (alt, headword) -> extra .idx rows pointing at the headword's article bytes. When an article has a
    lead (e.g. "→ cat"), it is stored just before the article: the headword's row skips it, alias rows include it,
    so an inflected form opens the full lemma article under a one-line pointer at no extra size.
    variants: (alt, headword) -> extra .idx rows pointing at the headword's article itself, without its lead
    (Love, LoVe -> love, whose article holds all three)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    data = bytearray()
    loc: dict[str, tuple[int, int]] = {}
    led: dict[str, tuple[int, int]] = {}
    for word, html, *lead in articles:
        b = html.encode("utf-8")
        if word in loc:
            continue
        lb = lead[0].encode("utf-8") if lead and lead[0] else b""
        if lb:
            led[word] = (len(data), len(lb) + len(b))
        loc[word] = (len(data) + len(lb), len(b))
        data += lb + b
    rows = [(w, o, s) for w, (o, s) in loc.items()]
    n_alias = 0
    for alt, head in variants:
        if alt not in loc and head in loc:
            rows.append((alt, *loc[head]))
            loc[alt] = loc[head]
            n_alias += 1
    for alt, head in aliases:
        if alt not in loc and head in loc:
            o, s = led.get(head, loc[head])
            rows.append((alt, o, s))
            loc.setdefault(alt, (o, s))
            n_alias += 1
    rows.sort(key=lambda r: sort_key(r[0]))
    idx = bytearray()
    ordinal = {}
    for i, (w, o, s) in enumerate(rows):
        idx += w.encode("utf-8") + b"\0" + struct.pack(">II", o, s)
        ordinal.setdefault(w, i)
    if len(data) >= 2**32:
        raise ValueError(".dict exceeds 4 GiB; 64-bit offsets not supported by this writer")
    (out_dir / f"{basename}.idx").write_bytes(idx)
    if compress:
        write_dictzip(bytes(data), out_dir / f"{basename}.dict.dz")
    else:
        (out_dir / f"{basename}.dict").write_bytes(data)

    syn_rows = sorted({(a, ordinal[h]) for a, h in synonyms if h in ordinal and a not in ordinal}, key=lambda r: sort_key(r[0]))
    if syn_rows:
        syn = bytearray()
        for a, i in syn_rows:
            syn += a.encode("utf-8") + b"\0" + struct.pack(">I", i)
        (out_dir / f"{basename}.syn").write_bytes(syn)

    ifo = ["StarDict's dict ifo file", "version=3.0.0", f"bookname={bookname}", f"wordcount={len(rows)}",
           f"idxfilesize={len(idx)}", "sametypesequence=h", f"date={time.strftime('%Y.%m.%d')}"]
    if syn_rows:
        ifo.append(f"synwordcount={len(syn_rows)}")
    if author:
        ifo.append(f"author={author}")
    if website:
        ifo.append(f"website={website}")
    ifo.append("description=" + description.replace("\n", "<br>"))
    (out_dir / f"{basename}.ifo").write_text("\n".join(ifo) + "\n", encoding="utf-8")
    return {"articles": len(loc) - n_alias, "aliases": n_alias, "idx_rows": len(rows), "syn": len(syn_rows), "dict_bytes": len(data)}
