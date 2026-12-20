"""Merge all intermediate sources into the canonical dataset.

Outputs
    dataset/eve.jsonl.gz   one JSON object per headword (see docs/SCHEMA.md)
    dataset/eve.sqlite     same data, queryable: entries(headword, tier, cefr, zipf, data) + forms(form, lemma, tags)
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import sys
import time
import unicodedata
from collections import defaultdict
from functools import lru_cache

from wordfreq import tokenize, zipf_frequency

from common import DATASET, INTER, VI_POS_LABEL, clean_space, dedupe, read_jsonl, write_jsonl
from enrich_ai import attach_learner
from enrich_cleanup import cleanup
from enrich_collocations import attach_collocations
from enrich_examples import attach_examples
from enrich_family import attach_family
from enrich_ipa import fill_ipa

DATASET_VERSION = "2026.12"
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


def _letters(s: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", s.lower()))


def ipa_key(ipa: str) -> str:
    """A pronunciation without stress, syllable, length, optional-r and diacritic marks, to tell real differences
    (lead /lɛd/, /liːd/) from notation (/ˈwɔːtə/, /ˈwɔːtə(ɹ)/; /pɪə/, /pɪə̯/)."""
    s = "".join(c for c in unicodedata.normalize("NFD", ipa) if not unicodedata.combining(c))
    return re.sub(r"[ˈˌ.()ɹrːˑ‿ /\[\]]", "", s).replace("ɚ", "ə").replace("ɝ", "ɜ")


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
                # one translation in several capitalisations (December: tháng Mười hai, tháng Mười Hai, tháng mười hai)
                s["vi"] = list({v.casefold(): v for v in reversed(s["vi"])}.values())[::-1]
                if not s["vi"]:
                    del s["vi"]
        block["senses"] = pe["senses"]
        if pe.get("ipa"):
            block["_ipa"] = pe["ipa"]
        pos_blocks.append(block)

    # Vietnamese meanings: FVDP first, vi.wiktionary as fallback per POS
    vi_groups = []
    # FVDP (like older Vietnamese grammars) files determiners as adjectives (tính từ): which "nào", this "này",
    # my "của tôi". When Wiktionary has the word as a determiner and not as an adjective, they belong there.
    has = {b["pos"] for b in pos_blocks if b["senses"]}
    as_det = "determiner" in has and "adjective" not in has
    if fv:
        for g in fv["groups"]:
            pos = "determiner" if as_det and g["pos"] == "adjective" else g["pos"]
            vi_groups.append({"pos": pos, "pos_vi": g["pos_vi"], "meanings": g["meanings"], "source": "fvdp"})
    fv_pos = {g["pos"] for g in vi_groups}
    for e in vw or []:
        e = {**e, "pos": "determiner" if as_det and e["pos"] == "adjective" else e["pos"]}
        if e["pos"] in fv_pos and fv:
            continue
        # attestation notes for old spellings ("bắp (theo Ainsworth)") are not translations
        # nor are notes that it is the same word with other capitals ("dạng viết phân biệt chữ hoa – chữ thường của
        # pure land"): case variants share one article
        ms = [m for m in e["meanings"] if not re.search(r"\(theo [A-Z]|chữ hoa\s*[–-]\s*chữ thường", m["vi"])]
        # Its English examples, when they are the English sense's own, show which sense a meaning translates
        # (this, interjection: "cho biết sự chấp thuận…" with "— This!"). Untranslated, they only repeat it.
        shared = {_letters(x["en"]) for m in ms for x in m.get("examples") or []}
        ms = [{**m, "examples": [x for x in m.get("examples") or [] if x.get("vi")]} for m in ms]
        for m in ms:
            if not m["examples"]:
                del m["examples"]
        if ms:
            vi_groups.append({"pos": e["pos"], "pos_vi": e.get("pos_vi"), "meanings": ms, "source": "wiktionary-vi",
                              "shared": shared})

    def syllables(texts):
        return {t for x in texts for t in re.findall(r"\w+", x.lower()) if len(t) > 1}

    def web_only(b):
        # FVDP and the vi.wiktionary pages copied from it predate social media: their Vietnamese can't
        # describe a block that is only an Internet sense (sus "to suspend an account" ≠ "phát hiện ra")
        return bool(b["senses"]) and all("Internet" in (x.get("tags") or []) for x in b["senses"])

    vi_only = {}  # pos -> the block holding Vietnamese that no etymology confirms

    def unpaired(pos):
        if pos not in vi_only:
            blk = {"pos": pos or "other", "source": [], "senses": []}
            at = next((i for i, x in enumerate(pos_blocks) if x["pos"] == pos), len(pos_blocks))
            pos_blocks.insert(at, blk)
            vi_only[pos] = blk
        return vi_only[pos]

    def block_examples(b):
        return {_letters(x if isinstance(x, str) else x.get("text") or x.get("en") or "")
                for s in b["senses"] for x in s.get("examples") or []}

    for order, g in enumerate(vi_groups):
        cands = [b for b in pos_blocks if b["pos"] == g["pos"] and b["senses"] and not web_only(b)]
        same = [b for b in pos_blocks if b["pos"] == g["pos"] and b["senses"] and g.get("shared", set()) & block_examples(b)]
        target = None
        if len(same) == 1:
            target = same[0]
        elif len(cands) == 1:
            target = cands[0]
        elif cands:
            # homographs (bank = money / river): the etymology block whose own Vietnamese translations
            # (from Wiktionary) overlap the group's meanings most. Without overlap, any choice is a guess
            # (first block: retort "bình cổ cong" ≠ "a witty reply"; most current: bun "chú thỏ" ≠ "a joint"),
            # so the group stands on its own, ahead of the etymologies, without an English pairing.
            gs = syllables(m["vi"] for m in g["meanings"][:6])
            scored = [(len(gs & syllables([v for s in b["senses"] for v in s.get("vi", [])] + b.get("vi_other", []))), -i, b)
                      for i, b in enumerate(cands) if "vi" not in b]
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
            if scored and scored[0][0] > 0:
                target = scored[0][2]
        if target is None:
            target = unpaired(g["pos"])
        target.setdefault("vi", []).append({**{k: g[k] for k in ("pos_vi", "meanings", "source") if g.get(k)}, "order": order})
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
    ipa, audio, per = {}, [], []
    for b in pos_blocks:
        p = b.pop("_ipa", None)
        if p:
            for k in ("uk", "us"):
                if k in p and k not in ipa:
                    ipa[k] = p[k][0]
            audio.extend(p.get("audio", []))
            if p.get("uk") or p.get("us"):
                per.append((b, p))
    # heteronyms (lead /liːd/ and /lɛd/, present, close, use): each block keeps its own pronunciation, or the
    # entry would show the first etymology's for all of them (lead's metal for "to lead")
    if len({ipa_key((p.get("uk") or p["us"])[0]) for _, p in per}) > 1:
        for b, p in per:
            b["ipa"] = {k: p[k][0] for k in ("uk", "us") if p.get(k)}
    if not ipa and ipa_any:
        for k in ("uk", "us"):
            if ipa_any.get(k):
                ipa[k] = ipa_any[k][0]
    # FVDP's own transcriptions are not used: about one in five sampled was another word's (incompliant
    # "/ˌinkəmˈplaiəbl/"), lost symbols in the source font (unwitting "/nˈwiti/") or is in an outdated style
    # (enfold "/inˈfould/"). No pronunciation is better than a wrong one.
    if not ipa and vw:
        for e in vw:
            v = (e.get("ipa") or [""])[0]
            # IPA only: not a respelling ("bĭl'yən", "răn'dəm") and not FVDP's transcription copied over
            if v and not re.search(r"[ăĭŏŭĕāēīōū'’:]", v) and not (fv and fv.get("ipa") and
                                                                v.strip("/[] ") == fv["ipa"].strip("/[] ")):
                ipa["uk"] = v if v.startswith("/") else f"/{v}/"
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
    toks = tokenize(word, "en") if " " not in word else []
    if len(toks) == 1 and toks[0] != word.lower():
        # wordfreq strips what it does not count as a letter, so A+, /a, the- and -like got the frequency of a,
        # the and like (2,141 headwords, the- rated the most common word of all)
        entry["frequency"] = {"zipf": 0.0, "band": None, "note": f"wordfreq measures {toks[0]!r}, not this"}
    elif " " not in word:
        entry["frequency"] = {"zipf": round(z, 2), "band": freq_band(z)}
    else:
        entry["frequency"] = {"zipf": round(z, 2), "band": None, "note": "phrase: zipf of rarest token"}
    entry["pos"] = pos_blocks
    if fv:
        if fv.get("idioms"):
            entry["idioms"] = fv["idioms"]
        # FVDP's specialist glossaries (kinh tế, kỹ thuật…) are not used. On a general word they are unordered,
        # tied to no meaning and sometimes wrong (artificial: "thụ tinh nhân tạo", which is artificial insemination;
        # bank: "băng nhóm", a gang). As entries of their own, about one in eight sampled terms is wrong or doubtful
        # (on-floor transactions: "sở giao dịch", the exchange itself; dusk effect: "chu kỳ nén lạnh").
        if fv.get("see"):
            entry["see"] = fv["see"]
    srcs = sorted({s for b in pos_blocks for s in b["source"]} | ({"fvdp"} if fv else set()) | ({"cefr"} if cefr else set()))
    entry["sources"] = srcs
    return entry


def shape(w: str) -> int:
    """0 love, 1 Love, 2 LOVE, 3 LoVe."""
    return 0 if w == w.lower() else 1 if w == w[:1].upper() + w[1:].lower() else 2 if w == w.upper() else 3


# surnames, given names and small places (Sawyer: "A surname", "A minor city in Pratt County, Kansas") do not
# count towards a variant's size, or they would put Sawyer before sawyer
NAME_SENSE = re.compile(r"\b(surname|given name|county|township|town|city|village|hamlet|community|locality|commune|"
                        r"municipality|census-designated|unincorporated)\b", re.I)


def content_size(e: dict) -> int:
    """English senses plus Vietnamese meanings, not counting name and place senses."""
    return sum(sum(not NAME_SENSE.search(x["gloss"]) for x in b["senses"]) + len(b.get("vi") or []) for b in e["pos"])


def variant_key(e: dict, usage: dict | None = None):
    """Order of case variants (love, Love, LoVe):
    1. CEFR-listed first;
    2. a variant with content before one that has only name and place senses (Sawyer is a surname: sawyer leads);
    3. the spelling used most mid-sentence in the corpora (Japan 53,576 to japan 70), when the group has 20+ uses;
    4. one with Vietnamese meanings (FVDP lowercases its headwords, so its Vietnamese often sits on the lowercase
       spelling: june "tháng sáu");
    5. the most English senses and Vietnamese meanings; 6. letter case."""
    vi = (any(b.get("vi") or any(x.get("vi") for x in b["senses"]) for b in e["pos"])  # India: "Ấn Độ" on its sense
          or bool(e.get("idioms")))
    size = content_size(e)
    used = (usage or {}).get(e["headword"], 0)
    return (not e.get("cefr"), size == 0, -used, not vi, -size, shape(e["headword"]), e["headword"])


def group_case_variants(out: list[dict], counts: dict) -> int:
    """wordfreq ignores case, so love, Love and LoVe all got love's frequency, and with it tier 1 and the
    enrichment that goes with it. The main variant keeps the frequency; the others record it as theirs and get
    no frequency of their own. Returns the number of groups."""
    groups = defaultdict(list)
    for e in out:
        groups[e["headword"].lower()].append(e)
    spellings = defaultdict(int)
    for w, c in counts.items():
        spellings[w.lower()] += c
    n = 0
    for es in groups.values():
        if len(es) < 2:
            borrowed_frequency(es[0], counts, spellings)
            continue
        usage = {e["headword"]: counts.get(e["headword"], 0) for e in es}
        if sum(usage.values()) < 20:
            usage = {}  # too few uses to tell
        es.sort(key=lambda e: variant_key(e, usage))
        top = es[0]["headword"]
        if len(top) > 1 and " " not in top and top.isupper():
            # an acronym and a lowercase word are different words, so the acronym's Vietnamese says nothing about
            # the word: ARTS (an airbag system, "hệ thống… gối hơi") must not lead arts (the study of literature)
            low = [e for e in es[1:] if e["headword"] == e["headword"].lower() and content_size(e) > content_size(es[0])
                   and not (es[0].get("cefr") and not e.get("cefr"))]
            if low:
                lead = max(low, key=content_size)
                es.remove(lead)
                es.insert(0, lead)
        main = es[0]["headword"]
        es[0]["case_variants"] = [e["headword"] for e in es[1:]]
        for e in es[1:]:
            e["variant_of"] = main
            e["frequency"] = {"zipf": 0.0, "band": None, "note": f"case variant of {main}, which holds the frequency"}
        n += 1
    return n


def borrowed_frequency(e: dict, counts: dict, spellings: dict) -> None:
    """A word alone in its case group can still carry another spelling's frequency when EVE lacks that spelling: nyc
    (texting for "nice") had NYC's 4.05 and was a core word, laval and tattersall had their places' and surnames'.
    When the corpora show this spelling is at most 5% of 20 or more mid-sentence uses, wordfreq's figure is scaled
    to its share (cad: 41 of 1,603, 3.41 -> 1.82), or dropped if it has none. CEFR words keep theirs. 2,424 entries."""
    w = e["headword"]
    tot, own = spellings.get(w.lower(), 0), counts.get(w, 0)
    z = e["frequency"]["zipf"]
    if " " in w or e.get("cefr") or not z or tot < 20 or own / tot > 0.05:
        return
    if own:
        z = round(z + math.log10(own / tot), 2)
        e["frequency"] = {"zipf": z, "band": freq_band(z), "note": f"scaled to this spelling's share of uses ({own} of {tot})"}
    else:
        e["frequency"] = {"zipf": 0.0, "band": None, "note": f"the corpora use only other spellings ({tot} uses)"}


FUNCTION = set("a an the to of in on at by for from with as or and but if so than that this these those his her its "
               "their my your our his them him it is are was were be been has have had do does did not no all any some up "
               "out off over into onto upon about such there".split())
ARTICLE = set("a an the his her its their my your our this that these those".split())


def phrase_frequency(out: list[dict], counts: dict) -> int:
    """Corpus frequency for multi-word headwords (give up 4.51, look after 3.99, in order to 5.41), on wordfreq's
    scale: the offset between corpus and wordfreq is measured on a sample of single words counted the same way.

    A count is the n-gram's, so it covers literal uses too ("go to" is counted in "go to school"), which is what a
    learner meets. It is not used for a phrase made only of function words with an article or possessive in it (to
    the, of a, of his): Wiktionary has those for a rare sense (rap songs; "every"), which the count says nothing
    about. Dropping phrases that Wiktionary also lists with a literal sense was tried: it removed a lot, come up
    with, work out and as soon as along with go to and do you."""
    toks = counts["tokens"]
    diffs = sorted(zipf_frequency(w, "en") - math.log10(c / toks * 1e9) for w, c in counts["calibration"].items() if c >= 5)
    offset = diffs[len(diffs) // 2]
    n = 0
    for e in out:
        w = e["headword"]
        c = counts["phrases"].get(w)
        if " " not in w or not c or e.get("variant_of"):
            continue
        parts = w.lower().split()
        if all(x in FUNCTION for x in parts) and ARTICLE & set(parts):
            continue
        z = round(math.log10(c / toks * 1e9) + offset, 2)
        e["frequency"] = {"zipf": z, "band": freq_band(z), "note": "phrase: counted with its forms in FineWiki and FineWeb-Edu"}
        n += 1
    return n


def tier_of(e) -> int:
    """1 core, 2 common, 3 extended."""
    z = e["frequency"]["zipf"]
    has_en = any(b["senses"] for b in e["pos"])
    has_gen_vi = any(b.get("vi") for b in e["pos"]) or e.get("idioms")
    multi = " " in e["headword"] or "-" in e["headword"]
    if e.get("cefr"):
        return 1
    if "counted" in e["frequency"].get("note", ""):  # a phrase counted in the corpora (phrase_frequency)
        if z >= 3.5:
            return 1
        if z >= 2.5 or (has_en and has_gen_vi):
            return 2
    elif multi:
        # wordfreq scores phrases by their rarest token, so use source coverage instead
        if has_en and has_gen_vi:
            return 2
    else:
        if z >= 3.0:
            return 1
        if z >= 1.5 or (has_en and has_gen_vi):
            return 2
    return 3


VI_LETTERS = re.compile(r"[đĐơƠưƯăĂ\u1ea0-\u1ef9]")
FVDP_MOJIBAKE = re.compile(r"[a-z][íóúý](?:s|ng|n)?\b.* |\s.*[a-z][íóúý](?:s|ng|n)?\b")  # "avogadrós number"


def not_english(w: str) -> bool:
    """Vietnamese Wiktionary also files Vietnamese words ("chiến tranh", "phở"), other scripts ("πίτσα", "白宮") and
    FVDP's mojibake ("other thíng equal") under English. Used only for words no English source has."""
    if VI_LETTERS.search(w) or FVDP_MOJIBAKE.search(w):
        return True
    return any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in w)


def rare_lowercase(low: str, up: str, counts: dict | None) -> bool:
    """The lowercase spelling is barely used beside the capitalised one."""
    if not counts:
        return False
    a, b = counts.get(low, 0), counts.get(up, 0)
    return a + b >= 20 and a <= 0.05 * b


def same_pos(r: dict, records) -> bool:
    have = {x["pos"] for x in records}
    return all(g.get("pos") in have for g in r["groups"] if g.get("pos"))


def clean_fvdp(fvdp: dict, known: set, english: set = frozenset(), core: set = frozenset(),
               counts: dict | None = None, wk: dict | None = None) -> tuple[dict, list]:
    """Headwords only FVDP has get extra scrutiny: its economics/IT glossaries were converted with a
    Vietnamese input method, which mangled some English ("Threshold analysí", "Faradaýs law",
    "data definition language (ĐL)"), and they duplicate common words in capitals ("Concentration").
    FVDP also lowercases names: its "december" ("tháng mười hai") is moved to December when English Wiktionary
    knows only that one spelling, and either it is a CEFR word (core) or the lowercase spelling is barely used:
    at most 5% of 20+ mid-sentence uses (counts; india 235 to India 79,971). In that second case every FVDP part of
    speech must be one the capitalised word has in Wiktionary: paraguay (a noun, "chè matê") stays off Paraguay,
    a country, while burmese (adjective, noun) moves to Burmese. A lowercase word English Wiktionary also has
    (june, a verb) stays: it may be that word.
    Returns the cleaned FVDP and the lowercase headwords moved."""
    from parse_fvdp import merge as fv_merge
    glossary = re.compile(r"\((Econ|Tech)\)")
    out, fold, lift = {}, [], []
    cased = defaultdict(list)
    for k in english:
        if k != k.lower():
            cased[k.lower()].append(k)
    for w, r in fvdp.items():
        if w == w.lower() and w not in english and len(cased[w]) == 1 and (
                w in core or (rare_lowercase(w, cased[w][0], counts) and same_pos(r, (wk or {}).get(cased[w][0], ())))):
            lift.append((cased[w][0], r))
        elif w in known:
            out[w] = r
        elif "=" in w:
            continue  # "access rate = access speed"
        elif w.lower() != w and (w.lower() in known or w.lower() in fvdp):
            ms = [m["vi"] for g in r["groups"] for m in g["meanings"]]
            if not (ms and all(glossary.match(m) for m in ms)):  # else: a glossary copy of a common word
                fold.append(r)
        else:
            out[w] = r
    for r in fold:
        low = r["word"].lower()
        base = out.get(low) or {"word": low, "ipa": None, "groups": [], "idioms": [], "specialist": []}
        out[low] = fv_merge(json.loads(json.dumps(base)), r)
    for up, r in lift:
        base = out.get(up) or {"word": up, "ipa": None, "groups": [], "idioms": [], "specialist": []}
        out[up] = fv_merge(json.loads(json.dumps(base)), {**r, "word": up})
        print(f"    fvdp {r['word']} -> {up}: {'; '.join(m['vi'] for g in r['groups'] for m in g['meanings'])[:90]}",
              file=sys.stderr)
    for r in out.values():
        secs = {}
        for sec in r.get("specialist") or []:
            k = (sec["domain"], sec["field"])
            secs[k] = secs.get(k) or {**sec, "terms": []}
            secs[k]["terms"] = dedupe(secs[k]["terms"] + sec["terms"])
        if r.get("specialist"):
            r["specialist"] = list(secs.values())
    return out, [r["word"] for _, r in lift]


def drop_english_typos(fvdp: dict, vocab: set) -> int:
    """FVDP's English idioms and example sentences carry typos ("to lock the stablw door after the horse has
    been stolen", "the reek of tobaco", "sauce for the goose is suace for the gander"): about 2% of both.
    An idiom or example goes when one of its words is unknown to wordfreq and to English Wiktionary (which
    still knows the rare real ones: kailyard, dimissory, jugful)."""
    @lru_cache(maxsize=None)
    def ok(t):
        lo = t.lower()
        return zipf_frequency(t, "en") > 0 or lo in vocab or lo.split("'")[0] in vocab
    def clean(s):
        return all(ok(t) for t in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", s))
    n = 0
    for r in fvdp.values():
        for i in r.get("idioms") or []:
            if i["phrase"].count("[") != i["phrase"].count("]"):
                i["phrase"] = clean_space(re.sub(r"[\[\]]", "", i["phrase"]))   # "to save one's neck]"
        kept = [i for i in r.get("idioms") or [] if clean(i["phrase"])]
        n += len(r.get("idioms") or []) - len(kept)
        r["idioms"] = kept
        for m in [m for g in r["groups"] for m in g["meanings"]] + [m for i in kept for m in i["meanings"]]:
            ex = [e for e in m.get("examples") or [] if clean(e["en"])]
            n += len(m.get("examples") or []) - len(ex)
            m["examples"] = ex
    return n


def main():
    print("loading sources…", file=sys.stderr)
    fvdp = {r["word"]: r for r in read_jsonl(INTER / "fvdp.jsonl.gz")}
    viw = defaultdict(list)
    for r in read_jsonl(INTER / "wiktionary_vi.jsonl.gz"):
        viw[r["word"]].append(r)
    cefr = {r["word"]: r for r in read_jsonl(INTER / "cefr.jsonl.gz")}
    wk, form_ptr, infl, zcache, ipa_any = load_wiktionary()
    english = set(wk) | set(form_ptr) | {f for fs in infl.values() for f in fs}  # ax, pence: only forms of axe, penny
    case_counts = json.loads((INTER / "case_counts.json").read_text())
    fvdp, lifted = clean_fvdp(fvdp, set(wk) | set(viw), english, {w.lower() for w in cefr}, case_counts, wk)
    for w in lifted:
        viw.pop(w, None)  # Vietnamese Wiktionary's "december" is a copy of FVDP's, now on December
    en_vocab = {w.lower() for w in wk} | {f.lower() for f in form_ptr} | {f.lower() for fs in infl.values() for f in fs}
    print(f"  fvdp idioms/examples dropped for English typos: {drop_english_typos(fvdp, en_vocab):,}", file=sys.stderr)
    for w in [w for w in viw if w not in wk and w not in fvdp and not_english(w)]:
        del viw[w]
    # Vietnamese Wiktionary imported FVDP, including the accented headwords that carry another word's article
    # (début: "khéo tay", séance: "khiêu dâm"); its Vietnamese for those headwords is not used either
    for w in json.loads((INTER / "fvdp_rejected.json").read_text()):
        viw.pop(w, None)
    # It also copied FVDP's damage: arse "kho chứa vũ khí đạn dược" (arsenal's article), unsurpassed "không
    # trội hn". Where FVDP's article lost letters or carries the next word's, its copy is not a fallback either.
    for w in json.loads((INTER / "fvdp_damaged.json").read_text()):
        viw.pop(w, None)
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
        if not e["pos"] and not e.get("idioms"):
            continue
        if w in form_of:
            e["form_of"] = form_of[w][:4]
        out.append(e)
        if i % 200000 == 0:
            print(f"  {i:,}", file=sys.stderr)
    print(f"  {group_case_variants(out, case_counts):,} case-variant groups: frequency kept by the main variant", file=sys.stderr)
    print(f"  {phrase_frequency(out, json.loads((INTER / 'phrase_counts.json').read_text())):,} phrases with a corpus "
          f"frequency", file=sys.stderr)
    for e in out:
        w = e["headword"]
        e["tier"] = tier_of(e)
        if " " in w and e["tier"] <= 3:
            phrases[w.split(" ", 1)[0]].append((w, e["frequency"]["zipf"]))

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
            # forms only another page links here, not listed on the lemma's own page (toll claims to be a past
            # participle of tell; tell lists told)
            claimed = sorted(f for f in set(fs) if f not in infl.get(lemma, ()))
            if claimed:
                byword[lemma]["claimed_forms"] = claimed[:60]

    print("enriching…", file=sys.stderr)
    for step in (lambda: cleanup(byword), lambda: attach_examples(byword, forms), lambda: fill_ipa(byword),
                 lambda: attach_family(byword), lambda: attach_collocations(byword), lambda: attach_learner(byword)):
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
