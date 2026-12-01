"""CMUdict (ARPAbet, General American) → IPA in the style of Wiktionary's US transcriptions.

Stress marks go before the stressed syllable's onset; syllables are split by the maximal-onset
principle over the legal English onsets below. Monosyllables carry no stress mark (as on Wiktionary).
"""
from __future__ import annotations

from common import SOURCES

VOWELS = {"AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ", "EH": "ɛ", "ER": "ɝ",
          "EY": "eɪ", "IH": "ɪ", "IY": "i", "OW": "oʊ", "OY": "ɔɪ", "UH": "ʊ", "UW": "u"}
CONS = {"B": "b", "CH": "t͡ʃ", "D": "d", "DH": "ð", "F": "f", "G": "ɡ", "HH": "h", "JH": "d͡ʒ", "K": "k",
        "L": "l", "M": "m", "N": "n", "NG": "ŋ", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ",
        "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ"}
ONSETS = {tuple(x.split()) for x in """
P R|P L|P Y|B R|B L|B Y|T R|T W|D R|D W|K R|K L|K W|K Y|G R|G L|G W|F R|F L|F Y|TH R|TH W|SH R|V Y|M Y|H Y|HH Y|N Y
S P|S T|S K|S M|S N|S L|S W|S F|S P R|S P L|S T R|S K R|S K W|S P Y|S K Y|S K L""".replace("\n", "|").split("|") if x.strip()}


def _onset_len(cluster: list[str]) -> int:
    """Longest legal onset at the end of an intervocalic consonant cluster."""
    for n in range(min(3, len(cluster)), 1, -1):
        if tuple(cluster[-n:]) in ONSETS:
            return n
    return 1 if cluster and cluster[-1] != "NG" else 0


def arpabet_to_ipa(phones: list[str]) -> str:
    # unstressed ER before a vowel is schwa + onset R: K ER0 IH1 Z M AH0 → /kəˈɹɪzmə/, not /kɚˈɪzmə/
    fixed = []
    for i, p in enumerate(phones):
        nxt = phones[i + 1] if i + 1 < len(phones) else ""
        if p == "ER0" and nxt[:2] in VOWELS:
            fixed += ["AH0", "R"]
        else:
            fixed.append(p)
    phones = fixed
    vidx = [i for i, p in enumerate(phones) if p[:2] in VOWELS and p[-1:].isdigit()]
    if not vidx:
        return ""
    starts = {}
    for k, vi in enumerate(vidx):
        if k == 0:
            starts[vi] = 0
            continue
        prev = vidx[k - 1]
        cluster = phones[prev + 1: vi]
        starts[vi] = vi - _onset_len(cluster)
    marks = {}
    if len(vidx) > 1:
        primary = next((k for k, vi in enumerate(vidx) if phones[vi][-1] == "1"), None)
        for k, vi in enumerate(vidx):
            s = phones[vi][-1]
            if s == "1" and k == primary:
                marks[starts[vi]] = "ˈ"
            elif s == "2" and primary is not None and k <= primary - 2:
                # CMUdict over-marks secondary stress; keep it only where Wiktionary would
                # (at least one syllable before the primary stress: /ˌɹɛɡjəˈleɪʃən/)
                marks[starts[vi]] = "ˌ"
    out = []
    for i, p in enumerate(phones):
        if i in marks:
            out.append(marks[i])
        base, stress = (p[:-1], p[-1]) if p[-1:].isdigit() else (p, None)
        if base in VOWELS:
            v = VOWELS[base]
            if stress == "0" and base == "AH":
                v = "ə"
            elif stress == "0" and base == "ER":
                v = "ɚ"
            out.append(v)
        else:
            out.append(CONS[base])
    return "/" + "".join(out) + "/"


def load_cmudict() -> dict[str, str]:
    """word (lowercase) → IPA of its first (most common) pronunciation."""
    out = {}
    with open(SOURCES / "cmudict" / "cmudict.dict", encoding="utf-8") as f:
        for line in f:
            w, _, rest = line.partition(" ")
            if "(" in w or not rest:
                continue
            ipa = arpabet_to_ipa(rest.split("#")[0].split())
            if ipa:
                out.setdefault(w, ipa)
    return out
