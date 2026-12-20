"""Condense the Wiktextract English-edition extract (CC BY-SA 4.0 / GFDL) for English words.

Output: build/intermediate/wiktionary_en.jsonl.gz  (one record per word+pos+etymology)
        build/intermediate/wiktionary_forms.jsonl.gz  (form-of / alt-of pointers)
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict

from wordfreq import zipf_frequency

from common import INTER, SOURCES, canon_pos, clean_space, dedupe, nfc, read_jsonl, write_jsonl

SRC = SOURCES / "kaikki-en" / "kaikki.org-dictionary-English.jsonl.gz"

UK_TAGS = {"Received-Pronunciation", "UK", "British", "Southern-England", "Standard-Southern-British"}
US_TAGS = {"General-American", "US", "American"}

USEFUL_TAGS = {
    "transitive", "intransitive", "ditransitive", "ambitransitive", "countable", "uncountable",
    "plural-only", "singular-only", "usually", "informal", "formal", "colloquial", "slang",
    "vulgar", "offensive", "derogatory", "humorous", "euphemistic", "literary", "poetic",
    "archaic", "obsolete", "dated", "rare", "nonstandard", "figuratively", "idiomatic",
    "British", "UK", "US", "Australia", "Canada", "Ireland", "Scotland", "New-Zealand",
    "India", "South-Africa", "Commonwealth", "historical", "technical", "jargon", "Internet",
    "childish", "pejorative", "ironic", "attributive", "predicative", "copulative", "ergative",
    "reflexive", "auxiliary", "modal", "not-comparable", "comparable", "proscribed",
    "abbreviation", "acronym", "initialism", "honorific", "endearing", "sarcastic",
}
FORM_TAGS_SKIP = {"table-tags", "inflection-template", "class", "romanization", "canonical", "multiword-construction", "error-unknown-tag"}
KEY_FORM_TAGS = [
    ({"plural"}, "plural"),
    ({"third-person", "singular", "present"}, "3sg"),
    ({"present", "participle"}, "ing"),
    ({"past"}, "past"),
    ({"past", "participle"}, "pp"),
    ({"comparative"}, "comparative"),
    ({"superlative"}, "superlative"),
]


def clean_ety(t: str | None) -> str | None:
    if not t:
        return None
    lines = [l.strip() for l in t.split("\n")]
    if lines and lines[0].lower().startswith("etymology tree"):
        # drop the tree block: it ends at the first line that reads like prose
        i = 1
        while i < len(lines) and not (len(lines[i]) > 45 or lines[i][:5] in ("From ", "Borro", "Proba", "Possi", "Uncer", "Unkno", "Coine", "Short", "Clipp", "Blend", "Compo", "Back-", "Deriv", "Calqu", "Ultim", "Learn")):
            i += 1
        lines = lines[i:]
    t = clean_space(" ".join(l for l in lines if l))
    return t or None


def pick_ipa(sounds):
    uk, us, other = [], [], []
    for s in sounds or []:
        ipa = s.get("ipa")
        if not ipa or not ipa.startswith(("/", "[")):
            continue
        tags = set(s.get("tags") or [])
        if tags & UK_TAGS:
            uk.append(ipa)
        if tags & US_TAGS:
            us.append(ipa)
        if not tags:
            other.append(ipa)
    out = {}
    # phonemic /.../ preferred over phonetic [...]
    srt = lambda xs: sorted(dedupe(xs), key=lambda x: (not x.startswith("/")))
    if uk or other:
        out["uk"] = srt(uk or other)[:2]
    if us or other:
        out["us"] = srt(us or other)[:2]
    audio = [s.get("mp3_url") or s.get("ogg_url") for s in sounds or [] if s.get("mp3_url") or s.get("ogg_url")]
    if audio:
        out["audio"] = dedupe(audio)[:3]
    return out


INFL_TAGS = {"plural", "past", "participle", "present", "comparative", "superlative", "third-person"}
POS_FORMS = {"noun": {"plural"}, "verb": {"3sg", "ing", "past", "pp"}, "adjective": {"comparative", "superlative"}, "adverb": {"comparative", "superlative"}}


MARKED_FORM_TAGS = {"nonstandard", "archaic", "obsolete", "rare", "dialectal", "proscribed", "humorous"}


def key_forms(forms, word, pos):
    res, cands = {}, {}
    allowed = POS_FORMS.get(pos, set())
    allf = []
    for f in forms or []:
        form = f.get("form", "")
        tags = set(f.get("tags") or [])
        if not form or tags & FORM_TAGS_SKIP or form in ("-", "no-table-tags"):
            continue
        if f.get("source") in ("conjugation", "declension") and len(tags) > 3:
            continue
        if not tags & INFL_TAGS:
            continue
        if form != word:  # come, put, cut: the participle equals the word; a candidate, not a lookup form
            allf.append({"form": nfc(form), "tags": sorted(tags)})
        for need, label in KEY_FORM_TAGS:
            if label in allowed and need <= tags and not ({"participle"} & tags and label == "past" and "participle" not in need):
                cands.setdefault(label, []).append((nfc(form), tags))
    for label, cs in cands.items():
        std = [c for c in cs if not c[1] & MARKED_FORM_TAGS] or cs  # badder, more bad (nonstandard) never beat worse
        if label in ("comparative", "superlative") and len(std) > 1:
            # Wiktionary often lists a coined one-word form first (disgustinger, lovingest): use it only when
            # people actually write it, otherwise the periphrastic "more/most ..." form
            words = [c for c in std if " " not in c[0]]
            phr = [c for c in std if c[0].startswith(("more ", "most "))]
            if words and phr and zipf_frequency(words[0][0], "en") < 1.0:
                std = phr
        res[label] = std[0][0]
    return res, allf


def word_list(items, n=12):
    out = []
    for it in items or []:
        w = it.get("word")
        if w and not w.startswith(("Thesaurus:", "Wikisaurus:")):
            out.append(nfc(w))
    return dedupe(out)[:n]


def pick_examples(exs, n=3):
    ex_, quo = [], []
    for e in exs or []:
        t = clean_space(e.get("text") or "")
        if not t or len(t) > 220:
            continue
        item = {"text": t}
        if e.get("bold_text_offsets"):
            item["bold"] = e["bold_text_offsets"][:3]
        if e.get("translation"):
            item["translation"] = e["translation"]
        (quo if e.get("type") == "quotation" else ex_).append(item)
    return (ex_ + quo)[:n], len(ex_)


def _toks(s: str) -> set:
    return {t for t in re.findall(r"[a-z]+", (s or "").lower()) if len(t) > 2}


# Misspelt Vietnamese translations, each listed next to the correct form (hinder: "cả trở" beside "cản trở").
# Found by pairing every translation with a one-letter-shorter or doubled-letter twin in the same list; of
# the 93 such pairs, the rest are real variants (căn tin/căng tin, ăngten/ăng-ten, tịch thu/tịch thâu).
VI_TYPOS = {"cả trở", "phưng tây", "khí qun", "ôông", "rê-mô-lô"}


def condense(rec):
    word = nfc(rec["word"])
    pos = canon_pos(rec.get("pos"))
    senses, form_of = [], []
    for s in rec.get("senses") or []:
        tags = set(s.get("tags") or [])
        fo = s.get("form_of") or s.get("alt_of")
        if fo:
            for t in fo:
                if t.get("word"):
                    form_of.append({"lemma": nfc(t["word"]), "tags": sorted(tags - {"form-of", "alt-of"}), "kind": "form" if s.get("form_of") else "alt"})
        glosses = s.get("glosses") or []
        if not glosses:
            continue
        if "no-gloss" in tags or glosses[-1].startswith("Template:"):  # unexpanded: IMO's "Template:init of."
            continue
        exs, n_plain = pick_examples(s.get("examples"))
        sense = {"gloss": clean_space(glosses[-1])}
        if len(glosses) > 1:
            sense["parent"] = clean_space(glosses[0])
        st = sorted(tags & USEFUL_TAGS)
        if st:
            sense["tags"] = st
        if s.get("topics"):
            sense["topics"] = s["topics"][:3]
        if s.get("qualifier"):
            sense["qualifier"] = s["qualifier"]
        if exs:
            sense["examples"] = exs
        syn = word_list(s.get("synonyms"), 8)
        ant = word_list(s.get("antonyms"), 6)
        if syn:
            sense["synonyms"] = syn
        if ant:
            sense["antonyms"] = ant
        if fo:
            sense["form_of"] = [nfc(t["word"]) for t in fo if t.get("word")]
        vi = [t for t in (s.get("translations") or []) if t.get("lang_code") == "vi" and t.get("word")
              and nfc(t["word"]) not in VI_TYPOS]
        if vi:
            words = dedupe(nfc(t["word"]) for t in vi)
            head = _toks(" ".join({t.get("sense") or "" for t in vi}))
            parent = next((x for x in senses if x["gloss"] == sense.get("parent")), None)
            if parent is not None and "vi" not in parent and \
                    len(head & _toks(parent["gloss"])) >= max(2, len(head & _toks(sense["gloss"])) + 1):
                # the table is headed by the parent sense, but the dump hangs it on a sub-sense: big's
                # "of a great size" (lớn, to, bự) on "Fat.", bother's "to annoy" (quấy rầy) on "Damn; curse."
                parent["vi"] = words
            else:
                sense["vi"] = words
        senses.append(sense)
    vi_tr = []
    for t in rec.get("translations") or []:
        if t.get("lang_code") == "vi" and t.get("word"):
            vi_tr.append({"word": nfc(t["word"]), "sense": t.get("sense"), **({"tags": t["tags"]} if t.get("tags") else {})})
    kf, allf = key_forms(rec.get("forms"), word, pos)
    out = {
        "word": word,
        "pos": pos,
        "pos_raw": rec.get("pos"),
        "ety_n": rec.get("etymology_number"),
        "ipa": pick_ipa(rec.get("sounds")),
        "forms": kf,
        "all_forms": dedupe(f["form"] for f in allf),
        "senses": senses,
    }
    hy = rec.get("hyphenations") or rec.get("hyphenation")
    if hy:
        parts = hy[0].get("parts") if isinstance(hy[0], dict) else hy
        if parts and len(parts) > 1:
            out["hyphenation"] = "·".join(parts)
    ety = clean_ety(rec.get("etymology_text"))
    if ety:
        out["etymology"] = ety[:600]
    for k, n in (("synonyms", 12), ("antonyms", 8), ("derived", 40), ("related", 15)):
        wl = word_list(rec.get(k), n)
        if wl:
            out[k] = wl
    if vi_tr:
        out["vi_translations"] = vi_tr
    if form_of:
        out["form_of"] = dedupe(form_of, key=lambda f: (f["lemma"], tuple(f["tags"])))
    return out


def main():
    n_in = 0

    def rows():
        nonlocal n_in
        for rec in read_jsonl(SRC):
            n_in += 1
            if rec.get("lang_code") != "en" or not rec.get("word"):
                continue
            if n_in % 200000 == 0:
                print(f"  {n_in:,} records…", file=sys.stderr)
            yield condense(rec)

    n = write_jsonl(INTER / "wiktionary_en.jsonl.gz", rows())
    print(f"wiktionary_en: {n:,} entries from {n_in:,} records", file=sys.stderr)


if __name__ == "__main__":
    main()
