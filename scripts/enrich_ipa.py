"""Fill missing US IPA from CMUdict, but only when a related word confirms it.

CMUdict is right for ~98% of words; to keep EVE's error rate near zero a CMUdict pronunciation is
used only when its consonant skeleton begins with the skeleton of a related word whose IPA comes
from Wiktionary:
  * inflected forms: the lemma (smiled ← smile, buses ← bus, children ← child)
  * derived words:   the base found by suffix stripping (additionally ← additional, sadness ← sad)
Names and unconfirmable words are left without IPA.
"""
from __future__ import annotations

import re
import sys

from cmudict_ipa import load_cmudict

SUFFIXES = ["ically", "ally", "ly", "ness", "ment", "ments", "ity", "ities", "able", "ible", "ably", "ers", "er",
            "est", "ed", "ing", "ings", "es", "s", "ist", "ists", "ism", "ize", "ise", "ized", "ation", "ations",
            "ful", "less", "ous", "ive", "al", "ance", "ence", "ship", "hood", "y", "ish"]
VOWEL_CH = set("aæɑɒɔəɚɝeɛɪiɨoʊuʌyɐɜɘ")


def skeleton(ipa: str) -> str:
    s = ipa.split("/")[1] if ipa.count("/") >= 2 else ipa.strip("[]/")
    s = s.replace("t͡ʃ", "C").replace("d͡ʒ", "J").replace("tʃ", "C").replace("dʒ", "J").replace("ɾ", "t").replace("ɫ", "l")
    s = re.sub(r"[ˈˌ.ː()̀-̩̯ͯ]", "", s)
    return "".join(ch for ch in s if ch not in VOWEL_CH and ch not in "ɹrjw ")


def syllables(ipa: str) -> int:
    s = re.sub(r"[ˈˌ.ː()\u0300-\u036f̩̯/\[\]]", "", ipa)
    return len(re.findall(r"aɪ|aʊ|eɪ|oʊ|ɔɪ|əʊ|[aæɑɒɔəɚɝeɛɪiɨoʊuʌyɐɜɘ]", s))


FORM_ENDINGS = {"", "z", "s", "d", "t", "ŋ", "n", "st", "zd"}


def confirms_form(cand: str, ref: str) -> bool:
    sc, sr = skeleton(cand), skeleton(ref)
    return bool(sr) and sc.startswith(sr) and sc[len(sr):] in FORM_ENDINGS and 0 <= syllables(cand) - syllables(ref) <= 1


def confirms_derived(cand: str, ref: str) -> bool:
    sc, sr = skeleton(cand), skeleton(ref)
    return len(sr) >= 2 and sc.startswith(sr) and 0 <= syllables(cand) - syllables(ref) <= 3


def bases(word: str):
    for suf in SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            stem = word[: -len(suf)]
            yield stem
            yield stem + "e"
            if stem.endswith("i"):
                yield stem[:-1] + "y"
            if len(stem) > 3 and stem[-1] == stem[-2]:
                yield stem[:-1]


def fill_ipa(byword: dict) -> None:
    cmu = load_cmudict()

    def wikt_ipa(w):
        e = byword.get(w)
        ipa = (e or {}).get("ipa") or {}
        return None if ipa.get("src") else (ipa.get("us") or ipa.get("uk"))

    filled = {"form": 0, "derived": 0}
    skipped = 0
    for w, e in byword.items():
        if e.get("ipa") or " " in w or w[:1].isupper() or e["tier"] > 2:
            continue
        cand = cmu.get(w.lower())
        if not cand:
            continue
        how = None
        for fo in e.get("form_of") or []:
            ref = wikt_ipa(fo["lemma"])
            if ref and confirms_form(cand, ref):
                how = "form"
                break
        if not how:
            for b in bases(w):
                ref = wikt_ipa(b)
                if ref and confirms_derived(cand, ref):
                    how = "derived"
                    break
        if not how:
            skipped += 1
            continue
        e["ipa"] = {"us": cand, "src": "cmudict"}
        if "cmudict" not in e["sources"]:
            e["sources"] = sorted(e["sources"] + ["cmudict"])
        filled[how] += 1
    print(f"  cmudict: filled US IPA for {filled['form']:,} inflected and {filled['derived']:,} derived words; "
          f"{skipped:,} unconfirmed left blank", file=sys.stderr)
