"""Merge all intermediate sources into the canonical dataset.

Outputs
    dataset/eve.jsonl.gz   one JSON object per headword (see docs/SCHEMA.md)
    dataset/eve.sqlite     same data, queryable: entries(headword, tier, cefr, zipf, data) + forms(form, lemma, tags)
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from collections import defaultdict

from wordfreq import zipf_frequency

from common import DATASET, INTER, VI_POS_LABEL, clean_space, dedupe, read_jsonl, write_jsonl
from enrich_cleanup import cleanup
from enrich_collocations import attach_collocations
from enrich_examples import attach_examples
from enrich_family import attach_family
from enrich_ipa import fill_ipa

DATASET_VERSION = "2026.11"
CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]
STOP = set("a an the to of or and in on for with by as at from be is are one's oneself someone something sb sth".split())
POS_ORDER = ["verb", "noun", "adjective", "adverb", "preposition", "conjunction", "pronoun", "determiner",
             "interjection", "numeral", "phrase", "abbreviation", "prefix", "suffix", "proper noun"]


def toks(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]+", s.lower()) if t not in STOP and len(t) > 2}


def freq_band(z: float) -> int:
    for band, lim in ((5, 5.0), (4, 4.0), (3, 3.0), (2, 2.0), (1, 0.5)):
        if z >= lim:
            return band
    return 0


def load_wiktionary():
    """word -> list of POS entries (non-form-only); forms index."""
    entries: dict[str, list] = defaultdict(list)
    form_ptr: dict[str, list] = defaultdict(list)   # inflected/alt form -> [(lemma, tags)]
    infl: dict[str, set] = defaultdict(set)         # lemma -> inflected forms
    zcache = {}

    def z(w):
        if w not in zcache:
            zcache[w] = zipf_frequency(w, "en")
        return zcache[w]

    ipa_any: dict[str, dict] = {}                  # IPA from any record, incl. inflection-only ones
    n = 0
    for r in read_jsonl(INTER / "wiktionary_en.jsonl.gz"):
        n += 1
        w = r["word"]
        if r.get("ipa", {}).get("uk") or r.get("ipa", {}).get("us"):
            ipa_any.setdefault(w, r["ipa"])
        for f in r.get("form_of") or []:
            form_ptr[w].append((f["lemma"], f["tags"], f["kind"]))
        real = [s for s in r["senses"] if "form_of" not in s]
        if r.get("all_forms"):
            infl[w].update(r["all_forms"])
        if not real:
            continue
        if r["pos"] == "proper noun" and z(w) < 3.0:
            continue
        r["senses"] = real
        r.pop("all_forms", None)
        r.pop("form_of", None)
        entries[w].append(r)
        if n % 300000 == 0:
            print(f"  wiktionary {n:,}", file=sys.stderr)
    return entries, form_ptr, infl, zcache, ipa_any


def attach_vi_translations(pe: dict):
    """Attach entry-level Vietnamese translations to the best-matching English sense."""
    trs = pe.pop("vi_translations", None)
    if not trs:
        return
    sense_toks = [toks(s["gloss"] + " " + s.get("parent", "")) for s in pe["senses"]]
    leftovers = []
    for t in trs:
        if t["word"] == "bộm":  # known FVDP artefact copied into Wiktionary
            continue
        st = toks(t.get("sense") or "")
        best, score = None, 0.0
        for i, sk in enumerate(sense_toks):
            if not st or not sk:
                continue
            j = len(st & sk) / len(st | sk)
            if j > score:
                best, score = i, j
        if best is not None and score >= 0.2:
            pe["senses"][best].setdefault("vi", [])
            if t["word"] not in pe["senses"][best]["vi"]:
                pe["senses"][best]["vi"].append(t["word"])
        else:
            leftovers.append(t)
    if leftovers:
        pe["vi_other"] = dedupe((t["word"] for t in leftovers))


def build_entry(word, wk, fv, vw, cefr, z, ipa_any=None):
    pos_blocks = []
    for pe in wk:
        attach_vi_translations(pe)
        block = {"pos": pe["pos"], "source": ["wiktionary-en"]}
        for k in ("ety_n", "forms", "hyphenation", "etymology", "synonyms", "antonyms", "derived", "related", "vi_other"):
            if pe.get(k):
                block[k] = pe[k]
        for s in pe["senses"]:
            if s.get("vi"):
                s["vi"] = [v for v in s["vi"] if v != "bộm"]  # FVDP artefact copied into Wiktionary
                if not s["vi"]:
                    del s["vi"]
        block["senses"] = pe["senses"]
        if pe.get("ipa"):
            block["_ipa"] = pe["ipa"]
        pos_blocks.append(block)

    # Vietnamese meanings: FVDP first, vi.wiktionary as fallback per POS
    vi_groups = []
    if fv:
        for g in fv["groups"]:
            vi_groups.append({"pos": g["pos"], "pos_vi": g["pos_vi"], "meanings": g["meanings"], "source": "fvdp"})
    fv_pos = {g["pos"] for g in vi_groups}
    for e in vw or []:
        if e["pos"] in fv_pos and fv:
            continue
        vi_groups.append({"pos": e["pos"], "pos_vi": e.get("pos_vi"), "meanings": e["meanings"], "source": "wiktionary-vi"})

    def syllables(texts):
        return {t for x in texts for t in re.findall(r"\w+", x.lower()) if len(t) > 1}

    used = set()
    for g in vi_groups:
        cands = [b for b in pos_blocks if b["pos"] == g["pos"]]
        target = None
        if len(cands) > 1:
            # homographs (bank = money / river): pick the etymology block whose own Vietnamese
            # translations (from Wiktionary) overlap the group's meanings most
            gs = syllables(m["vi"] for m in g["meanings"][:6])
            scored = [(len(gs & syllables([v for s in b["senses"] for v in s.get("vi", [])] + b.get("vi_other", []))), -i, b)
                      for i, b in enumerate(cands) if "vi" not in b]
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
            if scored and scored[0][0] > 0:
                target = scored[0][2]
        if target is None:
            target = next((b for b in cands if id(b) not in used and "vi" not in b), None)
        if target is None:
            target = next((b for b in pos_blocks if b["pos"] == g["pos"]), None)
        if target is None:
            target = {"pos": g["pos"] or "other", "source": [], "senses": []}
            pos_blocks.append(target)
        used.add(id(target))
        target.setdefault("vi", []).append({k: g[k] for k in ("pos_vi", "meanings", "source") if g.get(k)})
        if g["source"] not in target["source"]:
            target["source"].append(g["source"])

    if cefr:
        for b in pos_blocks:
            if b["pos"] in cefr["levels"]:
                b["cefr"] = cefr["levels"][b["pos"]]

    capital = word[:1].isupper()

    def order(b):
        lvl = b.get("cefr")
        if capital and b["pos"] == "proper noun":
            return (-1, 0)
        return (CEFR_ORDER.index(lvl) if lvl else 9, POS_ORDER.index(b["pos"]) if b["pos"] in POS_ORDER else 20)

    # stable: keep Wiktionary order inside equal keys, but put CEFR-tagged POS first
    pos_blocks.sort(key=order)

    # pronunciation: Wiktionary UK/US, FVDP as fallback
    ipa, audio = {}, []
    for b in pos_blocks:
        p = b.pop("_ipa", None)
        if p:
            for k in ("uk", "us"):
                if k in p and k not in ipa:
                    ipa[k] = p[k][0]
            audio.extend(p.get("audio", []))
    if not ipa and ipa_any:
        for k in ("uk", "us"):
            if ipa_any.get(k):
                ipa[k] = ipa_any[k][0]
    if not ipa and fv and fv.get("ipa"):
        ipa["uk"] = fv["ipa"]
    if not ipa and vw:
        for e in vw:
            if e.get("ipa"):
                ipa["uk"] = e["ipa"][0] if e["ipa"][0].startswith("/") else f"/{e['ipa'][0]}/"
                break
    hy = next((b.pop("hyphenation") for b in pos_blocks if b.get("hyphenation")), None)
    for b in pos_blocks:
        b.pop("hyphenation", None)

    entry = {"headword": word}
    if ipa:
        entry["ipa"] = ipa
    if audio:
        entry["audio"] = dedupe(audio)[:3]
    if hy:
        entry["hyphenation"] = hy
    if cefr:
        entry["cefr"] = {"level": cefr["level"], "by_pos": cefr["levels"], "source": cefr["sources"]}
    if " " not in word:
        entry["frequency"] = {"zipf": round(z, 2), "band": freq_band(z)}
    else:
        entry["frequency"] = {"zipf": round(z, 2), "band": None, "note": "phrase: zipf of rarest token"}
    entry["pos"] = pos_blocks
    if fv:
        if fv.get("idioms"):
            entry["idioms"] = fv["idioms"]
        if fv.get("specialist"):
            entry["specialist"] = fv["specialist"]
        if fv.get("see"):
            entry["see"] = fv["see"]
    srcs = sorted({s for b in pos_blocks for s in b["source"]} | ({"fvdp"} if fv else set()) | ({"cefr"} if cefr else set()))
    entry["sources"] = srcs
    return entry


def tier_of(e) -> int:
    """1 core, 2 common, 3 extended, 4 specialist-only."""
    z = e["frequency"]["zipf"]
    has_en = any(b["senses"] for b in e["pos"])
    has_gen_vi = any(b.get("vi") for b in e["pos"]) or e.get("idioms")
    multi = " " in e["headword"] or "-" in e["headword"]
    if e.get("cefr"):
        return 1
    if multi:
        # wordfreq scores phrases by their rarest token, so use source coverage instead
        if has_en and has_gen_vi:
            return 2
    else:
        if z >= 3.0:
            return 1
        if z >= 1.5 or (has_en and has_gen_vi):
            return 2
    if has_en or has_gen_vi:
        return 3
    return 4


def main():
    print("loading sources…", file=sys.stderr)
    fvdp = {r["word"]: r for r in read_jsonl(INTER / "fvdp.jsonl.gz")}
    viw = defaultdict(list)
    for r in read_jsonl(INTER / "wiktionary_vi.jsonl.gz"):
        viw[r["word"]].append(r)
    cefr = {r["word"]: r for r in read_jsonl(INTER / "cefr.jsonl.gz")}
    wk, form_ptr, infl, zcache, ipa_any = load_wiktionary()
    print(f"  wiktionary words: {len(wk):,}  fvdp: {len(fvdp):,}  vi-wikt: {len(viw):,}  cefr: {len(cefr):,}", file=sys.stderr)

    words = set(wk) | set(fvdp) | set(viw)
    # CEFR words missing exact-case match: map to lowercase/capitalised variant present in sources
    cefr_by_word = {}
    for w, c in cefr.items():
        for cand in (w, w.lower(), w.capitalize()):
            if cand in words:
                cefr_by_word.setdefault(cand, c)
                break

    # forms index: inflected form -> lemma (only for lemmas we keep)
    def zz(w):
        return zcache.get(w) if w in zcache else zipf_frequency(w, "en")

    def plausible(form, lemma):
        # inflection tables occasionally carry unrelated words; irregulars are covered by form_of pointers
        return (" " in form) == (" " in lemma) and form[:1].lower() == lemma[:1].lower()

    forms = []
    for f, ptrs in form_ptr.items():
        for lemma, tags, kind in ptrs:
            if lemma in words and lemma != f:
                forms.append((f, lemma, ",".join(tags) or kind, kind))
    for lemma, fs in infl.items():
        if lemma in words:
            for f in fs:
                if f != lemma and plausible(f, lemma):
                    forms.append((f, lemma, "inflection", "form"))
    forms = dedupe(forms, key=lambda x: (x[0], x[1]))
    form_of = defaultdict(list)
    for f, lemma, tags, kind in forms:
        if kind == "alt" and f in wk:
            continue  # e.g. "take off" is not merely a nonstandard spelling of "takeoff"
        form_of[f].append({"lemma": lemma, "tags": tags})
    for f, lst in form_of.items():
        lst.sort(key=lambda x: -zz(x["lemma"]))

    # multi-word phrases grouped under their first word
    phrases = defaultdict(list)

    print("building entries…", file=sys.stderr)
    out = []
    for i, w in enumerate(sorted(words)):
        z = zcache.get(w)
        if z is None:
            z = zipf_frequency(w, "en")
        e = build_entry(w, wk.get(w, []), fvdp.get(w), viw.get(w), cefr_by_word.get(w), z, ipa_any.get(w))
        if not e["pos"] and not e.get("idioms") and not e.get("specialist"):
            continue
        if w in form_of:
            e["form_of"] = form_of[w][:4]
        e["tier"] = tier_of(e)
        if " " in w and e["tier"] <= 3:
            phrases[w.split(" ", 1)[0]].append((w, z))
        out.append(e)
        if i % 200000 == 0:
            print(f"  {i:,}", file=sys.stderr)

    byword = {e["headword"]: e for e in out}
    for head, ps in phrases.items():
        if head in byword:
            byword[head]["phrases"] = [p for p, _ in sorted(ps, key=lambda x: -x[1])[:40]]
    lemma_forms = defaultdict(list)
    for f, lemma, _, _ in forms:
        lemma_forms[lemma].append(f)
    for lemma, fs in lemma_forms.items():
        if lemma in byword:
            byword[lemma]["lookup_forms"] = sorted(set(fs))[:60]

    print("enriching…", file=sys.stderr)
    for step in (lambda: cleanup(byword), lambda: attach_examples(byword, forms), lambda: fill_ipa(byword),
                 lambda: attach_family(byword), lambda: attach_collocations(byword)):
        t0 = time.time()
        step()
        print(f"    ({time.time() - t0:.0f}s)", file=sys.stderr)

    meta = {"_meta": {"name": "eve-dictionary", "version": DATASET_VERSION, "entries": len(out),
                      "sources": json.load(open(DATASET.parent / "sources" / "SOURCES.json"))}}
    n = write_jsonl(DATASET / "eve.jsonl.gz", [meta, *out])
    print(f"dataset: {n - 1:,} entries -> dataset/eve.jsonl.gz", file=sys.stderr)

    db = DATASET / "eve.sqlite"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE entries(headword TEXT PRIMARY KEY, tier INT, cefr TEXT, zipf REAL, data TEXT);
        CREATE TABLE forms(form TEXT, lemma TEXT, tags TEXT, kind TEXT);
    """)
    con.execute("INSERT INTO meta VALUES('info', ?)", (json.dumps(meta["_meta"], ensure_ascii=False),))
    con.executemany("INSERT INTO entries VALUES(?,?,?,?,?)",
                    ((e["headword"], e["tier"], (e.get("cefr") or {}).get("level"), e["frequency"]["zipf"],
                      json.dumps(e, ensure_ascii=False)) for e in out))
    con.executemany("INSERT INTO forms VALUES(?,?,?,?)", forms)
    con.executescript("CREATE INDEX forms_form ON forms(form); CREATE INDEX entries_tier ON entries(tier);"
                      "CREATE INDEX entries_lower ON entries(lower(headword));")
    con.commit()
    con.close()
    tiers = defaultdict(int)
    for e in out:
        tiers[e["tier"]] += 1
    print(f"sqlite written; tiers: {dict(sorted(tiers.items()))}; forms: {len(forms):,}", file=sys.stderr)


if __name__ == "__main__":
    main()
