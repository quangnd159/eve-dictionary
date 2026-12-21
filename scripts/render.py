"""Render canonical entries to HTML articles.

Two profiles:
  rich  full article for desktop readers (GoldenDict, KOReader…): inline-styled typography, bword:// links, all senses, etymology
  lean  article for small e-readers (CrossInk/CrossPoint): only tags its renderer supports
        (b i u small br p div ol ul li h4), no CSS, trimmed senses/examples
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape as _esc

from common import VI_POS_LABEL


def esc(s: str) -> str:
    return _esc(s, quote=False)


def attr(s: str) -> str:
    return _esc(s, quote=True)


@dataclass(frozen=True)
class Profile:
    name: str
    rich: bool
    max_senses: int
    max_examples: int
    max_example_len: int
    max_vi_meanings: int
    max_vi_examples: int
    max_syn: int
    max_phrases: int
    max_idioms: int
    etymology: bool
    drop_rare_senses: bool
    max_bi_examples: int = 3  # Tatoeba English–Vietnamese sentences per part of speech
    max_collocates: int = 6   # collocates shown per pattern


RICH = Profile("rich", True, 60, 2, 220, 40, 3, 8, 40, 40, True, False)
LEAN = Profile("lean", False, 8, 1, 140, 8, 1, 4, 10, 10, False, True, max_bi_examples=2, max_collocates=4)

RARE = {"obsolete", "archaic", "dated", "rare", "historical"}
TAG_LABEL = {
    "transitive": "tr.", "intransitive": "intr.", "ambitransitive": "tr./intr.", "ditransitive": "ditr.",
    "countable": "C", "uncountable": "U", "not-comparable": "not comparable", "plural-only": "plural only",
    "singular-only": "singular only", "New-Zealand": "NZ", "South-Africa": "S. Africa",
}
TAG_SKIP = {"comparable", "usually"}
FORM_LABEL = [("3sg", ""), ("ing", ""), ("past", "past"), ("pp", "pp"), ("plural", "pl."),
              ("comparative", "comp."), ("superlative", "sup.")]
POS_ABBR = {"verb": "v", "noun": "n", "adjective": "adj", "adverb": "adv"}
FREQ_WORD = {5: "very common", 4: "common", 3: "less common", 2: "rare", 1: "very rare"}


# ── shared helpers ────────────────────────────────────────────────────────────

def bold_example(ex: dict) -> str:
    text = ex["text"]
    offs = sorted(o for o in ex.get("bold") or [] if 0 <= o[0] < o[1] <= len(text))
    out, pos = [], 0
    for a, b in offs:
        if a < pos:
            continue
        out.append(esc(text[pos:a]))
        out.append(f"<b>{esc(text[a:b])}</b>")
        pos = b
    out.append(esc(text[pos:]))
    return "".join(out)


def tag_list(sense: dict) -> list[str]:
    tags = [TAG_LABEL.get(t, t.replace("-", " ")) for t in sense.get("tags", []) if t not in TAG_SKIP]
    return tags + [t.replace("-", " ") for t in sense.get("topics", [])[:2]]


def senses_filtered(block: dict, p: Profile) -> list:
    ss = block.get("senses") or []
    if p.drop_rare_senses:
        common = [s for s in ss if not RARE & set(s.get("tags", []))]
        if len(common) >= 2 or (common and len(ss) > 3):
            ss = common
    return ss[: p.max_senses]


def examples_kept(exs, p: Profile) -> list[str]:
    out = []
    for ex in exs or []:
        if len(ex["text"]) > p.max_example_len:
            continue
        line = bold_example(ex)
        if ex.get("translation"):
            line += " — " + esc(ex["translation"])
        out.append(line)
        if len(out) >= p.max_examples:
            break
    return out


def form_bits(block: dict) -> list[tuple[str, str]]:
    forms = block.get("forms") or {}
    return [(lab, forms[k]) for k, lab in FORM_LABEL if k in forms]


DIGEST_SKIP = {"vulgar", "slang", "offensive", "obsolete", "archaic", "dated", "rare", "derogatory"}
# a one-line summary should be the plain main sense; sexual senses are often untagged in Wiktionary (bum: "To sodomize")
EXPLICIT_RE = re.compile(r"\b(sex|sexual|sodomi[sz]e|anal|anus|penis|vagina|genital|copulat|fuck|orgasm|masturbat|"
                         r"prostitut|porn|erect|ejaculat|semen|fellat|cunnilingu|blow ?job|tranny|faggot|nigg|kike)", re.I)
# a sense that is itself a pointer ("US and Oxford British English standard spelling of randomise.")
POINTER_GLOSS = re.compile(r"^(?!(?:a|an|the) )(?:.*\b(?:spelling|form|variant)|misspelling|plural|(?:past|present) "
                           r"(?:tense|participle)|comparative|superlative|abbreviation|initialism|acronym|clipping) "
                           r"of \S+(?: \S+){0,2}(?: \(.*\))?\.?$", re.I)
# "xem ess", "dạng thay thế của wind chimes", "cách viết khác của paving stone"
POINTER_VI = re.compile(r"^(?:(?:xem|như)\s+\S+\.?|(?:dạng (?:viết )?(?:thay thế|khác)|cách viết khác)\b.*\bcủa\b.*)$", re.I)


def vi_terms(texts) -> set:
    """The comma-separated Vietnamese terms, labels in brackets and classifiers left out:
    "(pháp lý) bắt giữ, giam" → {bắt giữ, giam}; "con mèo" → {mèo}."""
    out = set()
    for x in texts:
        for t in re.split(r"[,;]", re.sub(r"\([^)]*\)", " ", x.lower())):
            t = re.sub(r"^(?:con|cái|chiếc|quả|sự|cuộc|tấm|bức|ngôi)\s+(?=\S)", "", " ".join(t.split()))
            if t:
                out.add(t)
    return out


# syllables that carry no meaning of their own when matching Vietnamese ("sự", "người", "làm", "cho"…)
VI_STOP = set("sự người cái làm cho của và có không được một những các ra lại đi vào với bằng để con chiếc việc điều "
              "cuộc tính trở nên thành bị là ở trên dưới trong ngoài khi đã sẽ đang rất hơn nhất như thế nào gì ai này "
              "kia ấy đó nhiều ít vật nơi chỗ lúc hay hoặc mà thì từ học nghĩa bóng thông tục lóng".split())
EN_STOP = set("a an the to of in on at by for from with as or and not no be is are was were been being it its that this "
              "which who whom whose what one ones someone something somebody anything thing things way kind sort type "
              "act action state quality condition manner especially usually often also very more most any some such "
              "other another into out up down over about make makes cause causes become becomes having have has "
              "being person people used use etc particularly specifically".split())


def _content(phrase: str) -> list[str]:
    return [t for t in phrase.split() if t not in VI_STOP]


def back_translates(gloss: str, vis: list[str], lookup, headword: str = "") -> bool:
    """Whether an English gloss says what a Vietnamese meaning says, checked through the dictionary itself: a
    Vietnamese term of a content word in the gloss's defining head is one of the meaning's terms, or the content of
    one ("To absorb again": absorb → "hút" = "hút lại"). Whole terms only: "công thức" (recipe) is not matched by
    "công nhận" + "thức". Words of the headword's family count only when the gloss has no others ("A person who
    reads"); "a machine used to broadcast seeds" is not "người nói chuyện trên đài phát thanh"."""
    if not lookup:
        return False
    targets = vi_terms(vis)
    if not targets:
        return False
    head = re.split(r"[;.(]", gloss, 1)[0]
    words = lambda t: [w for w in re.findall(r"[a-z]+", t.lower()) if w not in EN_STOP and len(w) > 2]
    cut = re.split(r"\b(?:which|that|who|whom|where|when|during|especially|usually|e\.g)\b", head, 1)[0]
    ws = words(cut) or words(head)
    stem = headword.lower()[:5]
    own = [w for w in ws if stem and w.startswith(stem)]
    ws = [w for w in ws if w not in own] or own
    for w in set(ws):
        e = lookup(w)
        if not e:
            continue
        es = [e] + [x for x in (lookup(f["lemma"]) for f in (e.get("form_of") or [])[:1]) if x]  # reads → read
        vi = [m["vi"] for x in es for b in x.get("pos") or [] for g in b.get("vi") or [] for m in g["meanings"][:6]]
        vi += [v for x in es for b in x.get("pos") or [] for y in b.get("senses") or [] for v in y.get("vi") or []]
        for t in vi_terms(vi):
            if not _content(t):
                continue
            for g in targets:
                if t == g or _content(g) == _content(t) or (" " in t and re.search(rf"(?<!\w){re.escape(t)}(?!\w)", g)):
                    return True
    return False


def learner_for(lemma: dict, want: set | None) -> list:
    """The lemma's learner senses for the parts of speech an inflection can belong to (all when unknown)."""
    ls = lemma.get("learner") or []
    return [s for s in ls if s["pos"] in want] if want else ls


def digest_is_ai(lemma: dict, label: str | None, pos: set | None) -> bool:
    want = pos or set().union(*[LABEL_POS.get(x, set()) for x in (label or "").split(" / ")])
    return bool(learner_for(lemma, want))


def digest_parts(lemma: dict, p: Profile, label: str | None = None, pos: set | None = None,
                 form: str | None = None, lookup=None) -> tuple[str, str]:
    """Short Vietnamese + English summary of a lemma, shown in inflected-form articles. Only the matching part of
    speech is summarised ("hinder, comparative of hind" must not describe hind the deer), and the English line
    skips vulgar, slang and obsolete senses when a plain one exists."""
    vis, ens = [], []
    blocks = lemma.get("pos") or []
    want = pos or set().union(*[LABEL_POS.get(x, set()) for x in (label or "").split(" / ")])
    ls = learner_for(lemma, want)
    if ls:
        # went: "đi; đi đến" and "đi; rời đi" read "đi; đi đến; rời đi", each term once
        vi = "; ".join(dict.fromkeys(t.strip() for s in ls[:2] for t in s["vi"].split(";") if t.strip()))
        en = ls[0]["def"]
        if not p.rich:
            vi = vi if len(vi) <= 90 else vi[:88].rsplit(" ", 1)[0] + "…"
        return vi, en
    if want and any(b["pos"] in want for b in blocks):
        blocks = [b for b in blocks if b["pos"] in want]
    # merge.py pairs Vietnamese with an etymology only when that is certain; the rest sits in a block without
    # senses that speaks for the whole part of speech
    etys = [b for b in blocks if b.get("senses")]
    unpaired = [b for b in blocks if not b.get("senses") and b.get("vi")]
    if form and etys:
        # the etymologies whose own tables list the form: leaved is the past of leave "permit / sprout", not of
        # leave "depart" (left)
        listed = [b for b in etys if form in [x.strip() for v in (b.get("forms") or {}).values() for x in str(v).split(",")]]
        if 0 < len(listed) < len(etys):
            # unpaired Vietnamese may belong to an etymology the form isn't part of: wound is wind "twist",
            # and FVDP's "thổi" (blow) is wind "blow"
            etys, unpaired = listed, []
    # main etymology first: bore is the past of bear "carry", not of bear "depress prices"
    etys = sorted(etys, key=lambda b: -sum(1 for x in b.get("senses") or [] if not OLD_TAGS & set(x.get("tags") or [])))
    if "plural" in (label or "").split(" / "):
        # contents is the plural of content "what is contained", not of content "satisfaction" (uncountable)
        countable = [b for b in etys if any("countable" in (x.get("tags") or []) or "uncountable" not in (x.get("tags") or [])
                                            for x in b.get("senses") or [])]
        etys = countable or etys

    def senses(bs, skip):
        out = []
        for b in bs:
            ok = [x for x in b.get("senses") or []
                  if not skip & set(x.get("tags") or []) and not EXPLICIT_RE.search(x["gloss"])]
            if ok and POINTER_GLOSS.match(ok[0]["gloss"]):
                continue  # the block is mainly a variant (sus: "alternative spelling of suss"); its other senses
                # are fringe ("to suspend an account")
            out += [x for x in ok if not POINTER_GLOSS.match(x["gloss"])]
        # a historical first sense is not the word's meaning today (album: "In Ancient Rome, a white tablet")
        return [x for x in out if "historical" not in (x.get("tags") or [])] or out
    # The Vietnamese line is FVDP's groups for this part of speech in FVDP's own order (lay: "xếp, để, đặt", not the
    # intransitive "nằm" first, though only the latter matched an etymology). The English line must say what its
    # first meaning says, confirmed one of two ways: a sense's own Wiktionary translations include one of its terms
    # (arrested: "bắt giữ" = "to seize with the authority of the law", not the first sense "to stop a process"), or
    # one of the first three senses of an etymology translates back into it through the dictionary (reabsorbs:
    # "To absorb again" = "hút lại"). Otherwise only the Vietnamese is shown, even for a block with one sense:
    # Wiktionary's sense may not be the one FVDP translates (snailing: "bắt ốc sên" is not "to move very slowly";
    # broadcasters: "người nói chuyện trên đài phát thanh" is not "a machine used to broadcast seeds"). A dated, rare
    # or derogatory sense may stand in (gamp "umbrella"); vulgar, slang, offensive, sexual and obsolete senses never do.
    skip = DIGEST_SKIP - {"dated", "rare", "derogatory"}
    pool = etys + unpaired
    groups = sorted(((g.get("order", 99), i, g) for i, b in enumerate(pool) for g in b.get("vi") or []), key=lambda x: x[:2])
    for k, (_, _, g) in enumerate(groups):
        # the main group first and fullest: laid is "xếp, để, đặt; sắp đặt; bày", before lay's intransitive "nằm"
        vis.extend([m["vi"] for m in g["meanings"] if not POINTER_VI.match(m["vi"]) and not FORM_VI.match(m["vi"])][:3 if k == 0 else 2])
    per_ety = [senses([b], skip) for b in etys]
    if not vis:
        ens = [x["gloss"] for us in per_ety for x in us][:1]
    else:
        # a whole term, not a shared syllable: boat "tàu thuyền" is not the incense boat ("thuyền hương"),
        # big "to, lớn" is not "fat" ("to béo")
        main = vi_terms(vis[:1])
        ens = [x["gloss"] for us in per_ety for x in us if vi_terms(x.get("vi") or []) & main][:1] or \
            [x["gloss"] for us in per_ety for x in us[:3]
             if back_translates(x["gloss"], vis[:1], lookup, lemma.get("headword", ""))][:1]
    # FVDP repeats a meaning across groups, sometimes behind a label: databus "(Tech) mẫu tuyến dữ liệu", "mẫu tuyến dữ liệu"
    once: dict[str, str] = {}
    for v in vis:
        once.setdefault(re.sub(r"^\([^)]*\)\s*", "", v), v)
    vi = "; ".join(list(once.values())[:3])
    en = ens[0] if ens else ""
    if not p.rich:
        vi = vi if len(vi) <= 90 else vi[:88].rsplit(" ", 1)[0] + "…"
        en = en if len(en) <= 110 else en[:108].rsplit(" ", 1)[0] + "…"
    return vi, en


# vi.wiktionary glosses that only restate the inflection ("số nhiều của cat", "quá khứ và phân từ quá khứ của leave")
FORM_VI = re.compile(r"^(?:dạng|động từ|quá khứ|phân từ|số nhiều|so sánh|cấp so sánh)\b.*\bcủa \S+$")
MINOR_TAGS = {"obsolete", "archaic", "dated", "rare", "dialectal", "nonstandard"}


def form_gloss_block(b: dict) -> bool:
    """A POS block that only says 'this is an inflection of X' (already shown by the form-of line)."""
    vis = [m["vi"] for g in b.get("vi") or [] for m in g["meanings"]]
    return not b.get("senses") and not b.get("examples_vi") and bool(vis) and all(FORM_VI.match(v) for v in vis)


def content_blocks(e: dict) -> list[dict]:
    """POS blocks without the vi.wiktionary lines that only restate the inflection ("số nhiều của dog")."""
    blocks = e.get("pos") or []
    if not e.get("form_of"):
        return blocks
    out = []
    for b in blocks:
        if form_gloss_block(b):
            continue
        if any(FORM_VI.match(m["vi"]) for g in b.get("vi") or [] for m in g["meanings"]):
            groups = [{**g, "meanings": [m for m in g["meanings"] if not FORM_VI.match(m["vi"])]} for g in b["vi"]]
            b = {**b, "vi": [g for g in groups if g["meanings"]]}
        out.append(b)
    return out


def own_part(e: dict, lem: dict) -> dict:
    """An inflection's entry without what its lemma's article already shows: FVDP often copies the lemma's
    meanings and idioms under irregular forms (taken, men). Used when the lemma's article follows."""
    lvi = set(_vi_meanings(lem))
    lid = {i["phrase"] for i in lem.get("idioms") or []}
    blocks = []
    for b in content_blocks(e):
        groups = [{**g, "meanings": [m for m in g["meanings"] if m["vi"] not in lvi]} for g in b.get("vi") or []]
        b = {**b, "vi": [g for g in groups if g["meanings"]]}
        if b["vi"] or b.get("senses") or b.get("examples_vi"):
            blocks.append(b)
    return {**e, "form_of": e["form_of"], "pos": blocks,
            "idioms": [i for i in e.get("idioms") or [] if i["phrase"] not in lid]}


INFLECTION_TAGS = {"plural", "past", "participle", "gerund", "present", "third-person", "singular", "indicative",
                   "comparative", "superlative"}


def _vi_meanings(e: dict) -> list[str]:
    """FVDP's meanings of an entry, including those the learner layer moved onto English senses (take's "bắt,
    chiếm" now sits on its sense "to seize") or set aside (vi_other), so taken's copy of them is recognised."""
    out = [m["vi"] for b in e.get("pos") or [] for g in b.get("vi") or [] for m in g["meanings"]]
    out += [v for b in e.get("pos") or [] for s in b.get("senses") or [] for v in s.get("vi") or []]
    return out + [v for b in e.get("pos") or [] for v in b.get("vi_other") or []]


def prominent(e: dict, lookup) -> bool:
    """Whether the form-of lines lead the article. On a word with meanings of its own they do only when a lemma is
    about as common as the word or more (left: leave, found: find); dive opens with its own meanings, and
    "plural of diva" comes after them."""
    if not any(b.get("senses") for b in e.get("pos") or []):
        return True
    fz = (e.get("frequency") or {}).get("zipf", 0)
    nouny = any(b["pos"] == "noun" and b.get("senses") for b in e.get("pos") or [])
    return any((lem.get("frequency") or {}).get("zipf", 0) >= fz - 0.5
               and not (nouny and label in ("comparative", "superlative"))  # flyer the leaflet, not fly "smart"
               for _, label, lem in form_of_targets(e, lookup) if lem)


def single_lemma(e: dict, lookup) -> str | None:
    """The lemma, when an entry is an inflection (not a spelling variant) of exactly one shown word that leads it."""
    targets = [lemma for lemma, _, lem in form_of_targets(e, lookup) if lem]
    fo = (e.get("form_of") or [{}])[0]
    if (len(targets) == 1 and fo.get("lemma") == targets[0] and set(fo["tags"].split(",")) <= INFLECTION_TAGS
            and prominent(e, lookup)):
        return targets[0]
    return None


def pure_form_lemma(e: dict, lookup) -> str | None:
    """The lemma, when an entry is nothing but an inflection of one word (cats, went, children, kept):
      * a single lemma, by an inflection (not a spelling variant or abbreviation, which keep their own card)
      * no English sense of its own beyond obsolete/rare ones, no collocations
      * whatever FVDP lists under the form repeats the lemma: ≥ 80% of its Vietnamese meanings, and all of its
        idioms, are also under the lemma
    Such an entry is better served by the lemma's full article (the lite build points the form at it)."""
    if not e.get("form_of") or e.get("collocations"):
        return None
    lemma = single_lemma(e, lookup)
    if not lemma:
        return None
    lem = lookup(lemma)
    blocks = content_blocks(e)
    if any(not MINOR_TAGS & set(s.get("tags") or []) for b in blocks for s in b.get("senses") or []):
        return None
    vis = [m["vi"] for b in blocks for g in b.get("vi") or [] for m in g["meanings"]]
    if vis and sum(v in set(_vi_meanings(lem)) for v in vis) < 0.8 * len(vis):
        return None
    if {i["phrase"] for i in e.get("idioms") or []} - {i["phrase"] for i in lem.get("idioms") or []}:
        return None
    return lemma


FORM_TAG_LABEL = [({"gerund"}, "-ing form"), ({"participle", "present"}, "-ing form"),
                  ({"participle", "past"}, "past participle"), ({"third-person"}, "3rd person singular"),
                  ({"past"}, "past"), ({"plural"}, "plural"), ({"comparative"}, "comparative"),
                  ({"superlative"}, "superlative")]


# form-of links that are wordplay, register notes or Wiktionary bookkeeping, not grammar: "beach: euphemistic of
# bitch", "ICU: Internet abbreviation of I see you", "boxer: attributive of boxers". Not shown on a word with meanings
# of its own (on a bare pointer entry like "pls" the link is all there is).
FORM_SKIP_TAGS = {"Internet", "slang", "euphemistic", "humorous", "offensive", "vulgar", "childish"}
# relations that are not "the same word in another form": never shown ("croucher: agent of crouch" is not a variant)
FORM_NEVER_TAGS = {"agent", "attributive", "feminine", "masculine", "pronunciation-spelling", "eye-dialect",
                   "ellipsis", "dialectal", "noun-from-verb", "proscribed"}
OLD_TAGS = {"obsolete", "archaic", "dated", "rare"}
TABLE_KEYS = [("3rd person singular", "verb", "3sg"), ("-ing form", "verb", "ing"), ("past", "verb", "past"),
              ("past participle", "verb", "pp"), ("plural", "noun", "plural"),
              ("comparative", "adjective", "comparative"), ("superlative", "adjective", "superlative"),
              ("comparative", "adverb", "comparative"), ("superlative", "adverb", "superlative")]
GRAMMAR_LABELS = {"plural", "past", "past participle", "-ing form", "3rd person singular", "comparative",
                  "superlative", "old 2nd person form"}
SPELLING_TAGS = {"alternative", "alt", "US", "UK", "Commonwealth", "British", "misspelling", "abbreviation",
                 "initialism", "acronym", "clipping"}


def form_label(tags: str) -> str:
    """Wiktextract tag lists ("participle,past", "UK,alternative") as a learner reads them."""
    t = set(tags.split(","))
    if "misspelling" in t:
        return "misspelling"  # torii: "misspelling,plural" of torus is not a plural
    if "second-person" in t and t & {"archaic", "obsolete", "dated"}:
        return "old 2nd person form"  # thou art, thou hadst (not "you were")
    for need, label in FORM_TAG_LABEL:
        if need <= t:
            return label
    if t & {"abbreviation", "initialism", "acronym", "clipping"}:
        return "short for"
    if "misspelling" in t:
        return "misspelling"
    if "US" in t:
        return "US spelling"
    if t & {"UK", "Commonwealth"}:
        return "UK spelling"
    if t & {"obsolete", "archaic", "dated"}:
        return "old form"
    if "diminutive" in t:
        return "diminutive"
    return "variant"  # alternative, alt, case variants, inflection, form


def mass_noun(e: dict) -> bool:
    """Every noun sense is uncountable (news, data): such a word is not used as anyone's plural."""
    ss = [s for b in e.get("pos") or [] if b["pos"] == "noun" for s in b.get("senses") or []]
    return len(ss) >= 2 and all("uncountable" in (s.get("tags") or []) for s in ss)  # (studies: 1 sense)


LABEL_POS = {"plural": {"noun"}, "past": {"verb"}, "past participle": {"verb"}, "-ing form": {"verb"},
             "3rd person singular": {"verb"}, "old 2nd person form": {"verb"},
             "comparative": {"adjective", "adverb"}, "superlative": {"adjective", "adverb"}}


def incidental_comparative(e: dict, lem: dict) -> bool:
    """number "comparative of numb", trigger "of trig", liver "of live", hinder "of hind": a word in its own right
    that only coincides with an -er/-est form. Either CEFR lists the word only as a noun or verb, or the adjective
    is uncommon and clearly rarer than the word."""
    by_pos = (e.get("cefr") or {}).get("by_pos") or {}
    if by_pos and not set(by_pos) & {"adjective", "adverb", "determiner", "pronoun"}:
        return True
    fz, lz = (e.get("frequency") or {}).get("zipf", 0), (lem.get("frequency") or {}).get("zipf", 0)
    return lz < 4.5 and fz >= lz + 0.3


def form_pos(e: dict) -> set:
    return {b["pos"] for b in e.get("pos") or []}


def relation(label: str) -> str:
    return label if label.endswith(" for") else label + " of"


def table_label(form: str, lem: dict, tagged: str) -> str | None:
    """What the lemma's own inflection tables say this form is ("3rd person singular / plural" for wrestles).
    Only parts of speech with Vietnamese meanings or a CEFR level count when there are any, so recommends reads
    "3rd person singular of recommend", not "plural of recommend" (a rare noun)."""
    blocks = lem.get("pos") or []
    real = [b for b in blocks if b.get("vi") or b.get("cefr")]
    # the main part of speech is the one with the most current senses, not the first listed (sacrament: noun, not
    # the archaic verb "to bind by an oath" that FVDP lists first)
    live = lambda b: sum(1 for x in b.get("senses") or [] if not OLD_TAGS & set(x.get("tags") or []))
    main = max(real or blocks, key=live)["pos"] if blocks else None
    hits = []
    for b in blocks:
        f = b.get("forms") or {}
        for label, pos, key in TABLE_KEYS:
            if b["pos"] == pos and form in [x.strip() for x in str(f.get(key, "")).split(",")]:
                # an extra reading counts when it is the lemma's main part of speech, has a CEFR level, or is what
                # the form's own entry says (cats: "plural", not "plural / 3rd person singular" of cat "hoist")
                if (b.get("vi") or b.get("cefr")) or not real:
                    if b["pos"] == main or b.get("cefr") or label == tagged:
                        hits.append(label)
    labels = []
    for label in hits:
        if label not in labels:
            labels.append(label)
    return " / ".join(labels) or None


MARKED_GRAMMAR = {"colloquial", "nonstandard", "proscribed", "dialectal", "informal", "humorous", "eye-dialect"}
# abbreviations whose letters do not spell their expansion (Latin libra, uncia, numero; veep, £sd)
LATIN_ABBR = {"lb", "lbs", "oz", "no", "nos", "veep", "lsd"}


def letters_in(abbr: str, full: str) -> bool:
    """An abbreviation's letters appear in order in what it stands for (sgt: sergeant, 14th: fourteenth)."""
    if abbr.lower().replace(".", "") == full.lower().replace(".", ""):
        return False  # lb. -> lb is the same abbreviation, not its expansion
    if abbr.lower().strip(".") in LATIN_ABBR:
        return True
    it = iter(full.lower())
    return all(c in it for c in abbr.lower() if c.isalpha())


def form_of_targets(e: dict, lookup):
    """(lemma, label, lemma entry) for the form-of lines worth showing. Grammar is shown only when the lemma agrees:
      * it has the part of speech the relation needs, and its own Wiktionary page lists this form
      * on a word with meanings of its own (saga, underground, lore), the lemma is a word learners meet (Vietnamese
        meanings or a CEFR level for that part of speech), the relation is not obsolete/archaic, and an -er/-est
        word is not an incidental comparative (number, trigger, hinder)
      * a second lemma is a word learners meet too (does: plural of doe; not has: plural of ha)
    The label comes from the lemma's tables when they say more (wrestles: 3rd person singular / plural)."""
    own = any(b.get("senses") for b in e.get("pos") or [])  # a word with meanings of its own, even archaic ones
    clean = [f for f in e.get("form_of") or [] if not set(f["tags"].split(",")) & (FORM_SKIP_TAGS | FORM_NEVER_TAGS)]
    fos = e.get("form_of") or []
    if lookup and fos and all(form_label(f["tags"]) == "short for" for f in fos):
        # TV: television before "tax value", whose phrase frequency is inflated by its common words
        def known(f):
            lem = lookup(f["lemma"]) or {}
            return (bool(lem.get("cefr")), any(b.get("vi") for b in lem.get("pos") or []))
        fos = sorted(fos, key=known, reverse=True)
    if lookup and len(fos) > 1:
        # sussing is suss "figure out", not only sus "suspend an account" (Internet), though both tables list it
        def web_only(f):
            lem = lookup(f["lemma"]) or {}
            bs = [b for b in lem.get("pos") or [] if b.get("senses") and e["headword"] in
                  [x.strip() for v in (b.get("forms") or {}).values() for x in str(v).split(",")]]
            return bool(bs) and all("Internet" in (x.get("tags") or []) for b in bs for x in b["senses"])
        kept = [f for f in fos if not web_only(f)]
        fos = kept or fos
    for k, fo in enumerate(fos[:2]):
        t = set(fo["tags"].split(","))
        if fo["tags"] == "plural" and mass_noun(e):
            continue  # "news: plural of new" is etymology, not grammar
        if t & FORM_NEVER_TAGS:
            continue
        if (own or clean) and (t & FORM_SKIP_TAGS or ("singular" in t and not t & {"third-person", "second-person"})):
            continue  # no "beach: euphemistic of bitch", "faux: singular of fauces", "ICU: short for I see you"
        if own and "misspelling" in t:
            continue
        if "second-person" in t and not t & {"archaic", "obsolete", "dated", "past"}:
            continue  # are: "you are" needs no "form of be" line
        label = form_label(fo["tags"])
        lem = lookup(fo["lemma"]) if lookup else None
        if label == "variant" and t <= {"inflection", "form"} and lem:
            # a bare inflection-table link (forswore -> forswear) is labelled by the lemma's tables, or not at all
            label = (table_label(e["headword"], lem, "") or "").split(" / ")[0]
            if not label:
                continue
        if label not in LABEL_POS and lem and lookup:
            fp = ({b["pos"] for b in e.get("pos") or [] if b.get("senses")}
                  or {b["pos"] for b in e.get("pos") or []} - {"other", "abbreviation", "symbol", "phrase"})
            lp = {b["pos"] for b in lem.get("pos") or [] if b.get("senses")}
            if label != "short for" and fp and lp and not fp & lp:
                continue  # roman candle (noun) is not a variant of Roman-candle (verb)
            if label == "short for" and not letters_in(e["headword"], fo["lemma"]):
                continue  # "(radio) Abbreviation of channel" parsed as ch -> radio; SOHO -> Home Office
            if label == "short for" and not (lem.get("cefr") or any(b.get("vi") for b in lem.get("pos") or [])
                                             or (lem.get("frequency") or {}).get("zipf", 0) >= 2.5):
                continue  # BHP is not best explained as "bacteriohopanepolyol"
        if label in LABEL_POS and lookup:
            blocks = [b for b in (lem or {}).get("pos") or [] if b["pos"] in LABEL_POS[label]]
            if not blocks:
                continue
            if e["headword"] not in (lem.get("lookup_forms") or []):
                continue
            if own and e["headword"] in (lem.get("claimed_forms") or []):
                continue  # only the form's own page says so; the lemma's page doesn't list it (toll -> tell,
                # backer -> back, lines -> horizontal)
            real = [b for b in blocks if b.get("vi") or b.get("cefr")]
            if (own or k) and not real:
                continue
            if own and t & OLD_TAGS:
                continue
            if label in ("comparative", "superlative") and own and incidental_comparative(e, lem):
                continue
            tl = table_label(e["headword"], lem, label)
            if not tl and t & MARKED_GRAMMAR and any(b.get("forms") for b in blocks):
                continue  # a colloquial or nonstandard link the lemma's tables don't list: laid is not shown as
                # "past participle of lie" (lie: lay, lain), nor lain as that of lay
            label = tl or label
        elif lookup and own:
            # on a word with meanings of its own, a variant / old form / abbreviation line must point to a more
            # common word (not hoist -> hoise), and a link carrying only a rarity tag is not shown (quire -> choir
            # "uncommon"). On a pure pointer entry (14th -> fourteenth) the link is the content and always stays.
            if not lem or (lem.get("frequency") or {}).get("zipf", 0) < (e.get("frequency") or {}).get("zipf", 0):
                continue
            if not t & SPELLING_TAGS:
                continue
        if k and (not lem or lem["frequency"]["zipf"] < 3.0):
            continue  # second lemma only when it is a common word (skip e.g. Scots "rin" for "ran")
        yield fo["lemma"], label, lem


def phrase_pool(e: dict, limit: int) -> list[str]:
    """Entry phrases plus multi-word derived terms, de-duplicated."""
    seen, out = set(), []
    for w in list(e.get("phrases") or []) + [d for b in e.get("pos") or [] for d in b.get("derived") or [] if " " in d]:
        if w not in seen and w != e.get("headword"):
            seen.add(w)
            out.append(w)
    return out[:limit]


# ── rich (full StarDict, e.g. GoldenDict) ─────────────────────────────────────────────────────────
# Inline styles only: StarDict articles are injected into a shared page, so a <style>
# block would leak into other dictionaries. Text colour is inherited, so the reader's
# own theme (incl. dark mode) still sets the base ink and font.

ACCENT = "#b4451f"   # part of speech, sense numbers, UK/US
VI = "#0f766e"       # everything Vietnamese
MUTED = "#5f6b7a"    # examples, labels, notes
LINK = "#1d5fa8"
RULE = "rgba(128,128,128,.3)"
CEFR_BG = {"A": "#2e7d32", "B": "#1565c0", "C": "#7b1fa2"}

S_LABEL = (f"color:{MUTED};font-size:.74em;font-weight:700;letter-spacing:.07em;"
           "text-transform:uppercase;margin-right:.5em")
S_HANG = "padding-left:{w}em"
S_MARK = "display:inline-block;width:{w}em;margin-left:-{w}em"


def sp(text: str, style: str) -> str:
    return f'<span style="{style}">{text}</span>'


def a(word: str, text: str | None = None) -> str:
    return f'<a href="bword://{attr(word)}" style="color:{LINK};text-decoration:none">{esc(text or word)}</a>'


def links(words) -> str:
    return ", ".join(a(w) for w in words)


def badge(level: str) -> str:
    bg = CEFR_BG.get(level[:1], MUTED)
    return (f'<span title="CEFR level {level}" style="display:inline-block;font-size:.7em;font-weight:700;'
            f'line-height:1.45;padding:0 .42em;border-radius:3px;color:#fff;background:{bg};'
            f'vertical-align:.15em;letter-spacing:.03em">{level}</span>')


AI_NOTE = "Viết bởi AI (Claude), dựa trên Wiktionary và FVDP; có thể có sai sót"


def ai_pill() -> str:
    return (f'<span title="{AI_NOTE}" style="display:inline-block;font-size:.66em;font-weight:700;line-height:1.4;'
            f'padding:0 .38em;border-radius:3px;border:1px solid {MUTED};color:{MUTED};vertical-align:.18em;'
            f'letter-spacing:.04em">AI</span>')


def hang(marker: str, body: str, w: float = 1.0, style: str = "") -> str:
    m = sp(marker, S_MARK.format(w=w))
    return f'<div style="{S_HANG.format(w=w)};{style}">{m}{body}</div>'


def row(label: str, body: str, style: str = "") -> str:
    return f'<div style="margin-top:.3em;{style}">{sp(label, S_LABEL)}{body}</div>'


def per_block_ipa(e: dict) -> bool:
    """Heteronyms (lead, present) carry a pronunciation on each block instead of one for the entry."""
    return any(b.get("ipa") for b in e.get("pos") or [])


def rich_ipa(ipa: dict) -> list[str]:
    uk, us = ipa.get("uk"), ipa.get("us")
    lab = f"color:{ACCENT};font-size:.72em;font-weight:700;letter-spacing:.05em;margin-right:.3em"
    if uk and us and uk != us:
        return [sp("UK", lab) + esc(uk), sp("US", lab) + esc(us)]
    return [esc(uk or us)] if uk or us else []


def lean_ipa(ipa: dict) -> str:
    uk, us = ipa.get("uk"), ipa.get("us")
    if uk and us and uk != us:
        return f"<b>UK</b> {esc(uk)}  <b>US</b> {esc(us)}"
    return esc(uk or us) if uk or us else ""


def rich_header(e: dict) -> str:
    bits = [] if per_block_ipa(e) else rich_ipa(e.get("ipa") or {})
    if e.get("cefr"):
        bits.append(badge(e["cefr"]["level"]))
    band = (e.get("frequency") or {}).get("band")
    if band:
        dots = sp("●" * band, "color:#d08c00") + sp("●" * (5 - band), f"color:{RULE}")
        bits.append(sp(f'{dots} {FREQ_WORD[band]}', f"color:{MUTED};font-size:.78em;letter-spacing:.02em")
                    .replace("<span style", f'<span title="frequency band {band}/5" style', 1))
    if e.get("hyphenation"):
        bits.append(sp(esc(e["hyphenation"]), f"color:{MUTED};font-size:.9em"))
    if not bits:
        return ""
    gap = sp("", "display:inline-block;width:.9em")
    return f'<div style="line-height:1.6;margin-bottom:.3em">{gap.join(bits)}</div>'


def rich_form_of(e: dict, lookup) -> str:
    out = []
    for lemma, tags, lem in form_of_targets(e, lookup):
        line = sp(esc(relation(tags)), f"color:{MUTED};font-style:italic") + f" <b>{a(lemma)}</b>"
        if lem and lem.get("cefr"):
            line += " " + badge(lem["cefr"]["level"])
        if lem:
            want = None if tags in LABEL_POS or " / " in tags else form_pos(e)
            vi, en = digest_parts(lem, RICH, tags, want, e["headword"], lookup)
            if vi and digest_is_ai(lem, tags, want):
                line += " " + ai_pill()
            if vi:
                line += f'<div style="color:{VI}">{esc(vi)}</div>'
            if en:
                line += f'<div style="color:{MUTED};font-size:.94em">{esc(en)}</div>'
        out.append(f'<div style="margin:.2em 0 .6em;padding:.4em .7em;border-radius:4px;'
                   f'background:rgba(128,128,128,.09)">{line}</div>')
    return "".join(out)


def rich_vi_panel(block: dict, p: Profile) -> str:
    lines, n = [], 0
    for g in block.get("vi") or []:
        for m in g["meanings"]:
            if n >= p.max_vi_meanings:
                break
            n += 1
            body = sp(esc(m["vi"]), f"color:{VI}")
            for ex in (m.get("examples") or [])[: p.max_vi_examples]:
                exl = f"<i>{esc(ex['en'])}</i>" + (sp(" — " + esc(ex["vi"]), f"color:{VI}") if ex.get("vi") else "")
                body += hang("›", exl, .8, f"color:{MUTED};font-size:.95em")
            lines.append(hang("•", body, .9, f"color:{VI}"))
    if not lines:
        return ""
    return (f'<div title="Nghĩa tiếng Việt" style="margin:.25em 0 .55em;padding:.05em 0 .05em .7em;'
            f'border-left:3px solid {VI}">{"".join(lines)}</div>')


def rich_sense(s: dict, num: str | None, p: Profile) -> str:
    body = ""
    tags = tag_list(s)
    if tags:
        body += sp(f"({esc(', '.join(tags))})", f"color:{MUTED};font-style:italic;font-size:.9em") + " "
    if s.get("parent") and s["parent"] != s["gloss"]:
        body += sp(esc(s["parent"]) + " ›", f"color:{MUTED};font-size:.88em") + " "
    body += esc(s["gloss"])
    if s.get("vi"):
        body += " " + sp("→ " + esc("; ".join(s["vi"][:6])), f"color:{VI};font-weight:600")
    for x in examples_kept(s.get("examples"), p):
        body += hang("›", f"<i>{x}</i>", .8, f"color:{MUTED};margin-top:.1em")
    for x in (s.get("vi_examples") or [])[: p.max_vi_examples]:
        body += hang("›", f"<i>{esc(x['en'])}</i>" + (sp(" — " + esc(x["vi"]), f"color:{VI}") if x.get("vi") else ""),
                     .8, f"color:{MUTED};margin-top:.1em")
    nyms = []
    if s.get("synonyms"):
        nyms.append(sp("≈", f"color:{MUTED}") + " " + links(s["synonyms"][: p.max_syn]))
    if s.get("antonyms"):
        nyms.append(sp("≠", f"color:{MUTED}") + " " + links(s["antonyms"][: p.max_syn]))
    if nyms:
        body += f'<div style="font-size:.9em;margin-top:.1em">{"&ensp;".join(nyms)}</div>'
    if num is None:
        return f'<div style="margin:.2em 0 .35em">{body}</div>'
    marker = sp(num, f"color:{ACCENT};font-weight:700")
    return hang(marker, body, 1.5, "margin:.2em 0 .35em")


def rich_block(b: dict, p: Profile, *, first: bool, show_cefr: bool, ety: str | None, skip: frozenset = frozenset()) -> str:
    head = sp(esc(b["pos"]), f"color:{ACCENT};font-weight:700;font-style:italic;font-size:1.08em")
    vi_pos = VI_POS_LABEL.get(b["pos"])
    if vi_pos:
        head += " " + sp(esc(vi_pos), f"color:{MUTED};font-style:italic")
    if show_cefr and b.get("cefr"):
        head += " " + badge(b["cefr"])
    if b.get("ipa"):
        head += sp(" ".join(rich_ipa(b["ipa"])), "margin-left:.6em;font-size:.92em")
    fb = form_bits(b)
    if fb:
        forms = " · ".join((f"<i>{lab}</i> " if lab else "") + esc(v) for lab, v in fb)
        head += sp(forms, f"color:{MUTED};font-size:.88em;margin-left:.6em")
    out = [f'<div style="margin-bottom:.15em">{head}</div>', rich_vi_panel(b, p)]

    ss = senses_filtered(b, p)
    for i, s in enumerate(ss, 1):
        out.append(rich_sense(s, None if len(ss) == 1 else str(i), p))
    bis = (b.get("examples_vi") or [])[: p.max_bi_examples]
    if bis:
        items = "".join(
            hang("›", bold_example({"text": x["en"], "bold": x["bold"]}) + f'<div style="color:{VI}">{esc(x["vi"])}</div>',
                 .8, "margin-top:.2em")
            for x in bis)
        out.append(row("Ví dụ", "", "margin-top:.45em") + items)
    if b.get("vi_other"):
        out.append(row("also", sp(esc(", ".join(b["vi_other"][:10])), f"color:{VI}")))
    if b.get("synonyms"):
        out.append(row("Synonyms", links(b["synonyms"][: p.max_syn])))
    if b.get("antonyms"):
        out.append(row("Antonyms", links(b["antonyms"][: p.max_syn])))
    words = [d for d in b.get("derived") or [] if " " not in d and d not in skip]
    if words:
        out.append(row("Derived", links(words[:15])))
    if ety:
        out.append(row("Origin", sp(esc(ety), f"color:{MUTED}"), "font-size:.93em"))
    style = "" if first else f"margin-top:.75em;padding-top:.55em;border-top:1px solid {RULE}"
    return f'<div style="{style}">{"".join(x for x in out if x)}</div>'


def rich_collocations(e: dict, p: Profile) -> str:
    """One line per pattern ("verb + decision: make, take, reach") with one attested example per POS."""
    out = []
    multi = len(e["collocations"]) > 1
    for pos, pats in e["collocations"].items():
        lines, example = [], None
        for label, items in pats.items():
            lab = esc(label.replace("{w}", e["headword"]))
            words = ", ".join(a(x.get("link", x["w"]), x.get("show")) for x in items[: p.max_collocates])
            lines.append(hang("", sp(lab, f"color:{MUTED};font-style:italic") + "&ensp;" + words, 0, "margin-top:.1em"))
            if example is None:
                example = next((x["ex"] for x in items[:3] if x.get("ex")), None)
        if example:
            lines.append(hang("›", f"<i>{bold_example(example)}</i>", .8, f"color:{MUTED};margin-top:.15em"))
        head = sp(esc(pos), f"color:{ACCENT};font-style:italic;font-size:.9em") if multi else ""
        out.append((f'<div style="margin-top:.15em">{head}</div>' if head else "") + "".join(lines))
    return row("Collocations", "") + "".join(out)


def learner_groups(e: dict) -> list[tuple[str, list]]:
    groups: dict[str, list] = {}
    for s in e.get("learner") or []:
        groups.setdefault(s["pos"], []).append(s)
    return list(groups.items())


def rich_learner(e: dict) -> str:
    out = [f'<div style="margin-bottom:.2em">{sp("Nghĩa thông dụng", S_LABEL)}{ai_pill()}</div>']
    for pos, ss in learner_groups(e):
        head = sp(esc(pos), f"color:{ACCENT};font-weight:700;font-style:italic")
        if VI_POS_LABEL.get(pos):
            head += " " + sp(esc(VI_POS_LABEL[pos]), f"color:{MUTED};font-style:italic")
        out.append(f'<div style="margin-top:.3em">{head}</div>')
        for i, s in enumerate(ss, 1):
            body = sp(esc(s["vi"]), f"color:{VI};font-weight:700")
            tags = " ".join(x for x in (s.get("grammar"), f"({s['label']})" if s.get("label") else "") if x)
            if tags:
                body += " " + sp(esc(tags), f"color:{MUTED};font-size:.88em")
            body += f'<div>{esc(s["def"])}</div>'
            ex = s.get("ex")
            if ex:
                body += hang("›", f"<i>{bold_example({'text': ex['en'], 'bold': ex.get('bold') or []})}</i>"
                             + f'<div style="color:{VI}">{esc(ex["vi"])}</div>', .8, f"color:{MUTED};margin-top:.1em")
            marker = sp(str(i) if len(ss) > 1 else "•", f"color:{ACCENT};font-weight:700")
            out.append(hang(marker, body, 1.5, "margin:.2em 0 .35em"))
    out.append(f'<div style="margin-top:.5em">{sp("Toàn bộ nghĩa · Wiktionary, FVDP", S_LABEL)}</div>')
    return (f'<div style="margin:.2em 0 .7em;padding:.35em .7em .1em;border-radius:4px;'
            f'background:rgba(15,118,110,.06)">{"".join(out[:-1])}</div>{out[-1]}')


def render_rich(e: dict, p: Profile, lookup=None) -> str:
    fo = rich_form_of(e, lookup)
    lead = prominent(e, lookup)
    out = [rich_header(e), fo if lead else ""]
    if e.get("learner"):
        out.append(rich_learner(e))
    blocks = content_blocks(e)
    level = (e.get("cefr") or {}).get("level")
    levels = {b["cefr"] for b in blocks if b.get("cefr")}
    show_cefr = len(levels) > 1 or bool(levels - {level})

    family = frozenset(m["word"] for m in e.get("family") or [])
    etys = [b.get("etymology") for b in blocks] if p.etymology else []
    distinct = list(dict.fromkeys(x for x in etys if x))
    seen = set()
    for i, b in enumerate(blocks):
        ety = None
        if len(distinct) > 1 and etys[i] and etys[i] not in seen:
            ety = etys[i]
            seen.add(ety)
        out.append(rich_block(b, p, first=i == 0, show_cefr=show_cefr, ety=ety, skip=family))
    if not lead:
        out.append(fo)

    tail = []
    if e.get("idioms"):
        items = "".join(
            hang("•", f"<b>{esc(i['phrase'])}</b> " + sp(esc("; ".join(m["vi"] for m in i["meanings"][:3])), f"color:{VI}"), .9)
            for i in e["idioms"][: p.max_idioms])
        tail.append(row("Thành ngữ", "") + items)
    if e.get("collocations"):
        tail.append(rich_collocations(e, p))
    if e.get("family"):
        fam = ", ".join(a(m["word"]) + sp(" " + POS_ABBR.get(m["pos"], ""), f"color:{MUTED};font-style:italic;font-size:.85em")
                        for m in e["family"])
        tail.append(row("Word family", fam))
    ph = phrase_pool(e, p.max_phrases)
    if ph:
        tail.append(row("Phrases", links(ph)))
    if len(distinct) == 1:
        tail.append(row("Origin", sp(esc(distinct[0]), f"color:{MUTED}"), "font-size:.93em"))
    if tail:
        out.append(f'<div style="margin-top:.75em;padding-top:.45em;border-top:1px solid {RULE}">{"".join(tail)}</div>')
    out.append(sp("Sources: " + esc(", ".join(e.get("sources", []))),
                  f"display:block;margin-top:.6em;color:{MUTED};font-size:.72em;opacity:.8"))
    return f'<div style="line-height:1.5">{"".join(x for x in out if x)}</div>'


# ── lean (StarDict lite, e.g. CrossInk) ───────────────────────────────────────
# CrossInk renders only bold/italic/underline, line breaks, <li> (bullet + indent) and
# <blockquote> (indent, no bullet). No sizes, no colour, no blank lines, and <ol> does
# not number. So hierarchy comes from capitals, bold, explicit numbers and indentation:
#
#   UK /…/  US /…/
#   B1 · very common
#   ADJECTIVE  tính từ · comp. more extraordinary · sup. most extraordinary   (POS underlined)
#      • lạ thường, khác thường            ← Vietnamese: bullets (own •; <li> draws "- ")
#           envoy extraordinary — công sứ đặc mệnh
#   1. Out of the ordinary. → phi thường  ← English: numbered
#           Except in extraordinary circumstances
#   Synonyms: exceptional, unparalleled
#   PHRASES …

def lean_quote(text: str) -> str:
    return f"<blockquote>{text}</blockquote>"


def lean_header(e: dict) -> str:
    lines = []
    if not per_block_ipa(e) and lean_ipa(e.get("ipa") or {}):
        lines.append(lean_ipa(e["ipa"]))
    meta = []
    if e.get("cefr"):
        meta.append(f"<b>{e['cefr']['level']}</b>")
    band = (e.get("frequency") or {}).get("band")
    if band:
        meta.append(FREQ_WORD[band])
    if meta:
        lines.append(" · ".join(meta))
    return "".join(f"<div>{x}</div>" for x in lines)


def lean_form_of(e: dict, lookup, p: Profile, digest: bool = True) -> str:
    out = []
    for lemma, tags, lem in form_of_targets(e, lookup):
        line = f"→ <i>{esc(relation(tags))}</i> <b>{esc(lemma)}</b>"
        if lem and lem.get("cefr"):
            line += f" · <b>{lem['cefr']['level']}</b>"
        out.append(f"<div>{line}</div>")
        if lem and digest:
            want = None if tags in LABEL_POS or " / " in tags else form_pos(e)
            vi, en = digest_parts(lem, p, tags, want, e["headword"], lookup)
            if vi:
                out.append(lean_quote("• " + esc(vi) + (" <i>(AI)</i>" if digest_is_ai(lem, tags, want) else "")))
            if en:
                out.append(lean_quote(f"<i>{esc(en)}</i>"))
    return "".join(out)


def lean_block(b: dict, p: Profile, show_cefr: bool) -> str:
    head = f"<b><u>{esc(b['pos'].upper())}</u></b>"
    if VI_POS_LABEL.get(b["pos"]):
        head += f"  <i>{esc(VI_POS_LABEL[b['pos']])}</i>"
    if show_cefr and b.get("cefr"):
        head += f" · <b>{b['cefr']}</b>"
    if b.get("ipa"):
        head += " · " + lean_ipa(b["ipa"])
    fb = form_bits(b)
    if fb:
        head += " · " + ", ".join((f"<i>{lab}</i> " if lab else "") + esc(v) for lab, v in fb)
    out = [f"<div>{head}</div>"]

    items, n = [], 0
    for g in b.get("vi") or []:
        for m in g["meanings"]:
            if n >= p.max_vi_meanings:
                break
            n += 1
            li = esc(m["vi"])
            for ex in (m.get("examples") or [])[: p.max_vi_examples]:
                li += lean_quote(f"<i>{esc(ex['en'])}</i>" + (f" — {esc(ex['vi'])}" if ex.get("vi") else ""))
            items.append(lean_quote("• " + li))
    out += items

    ss = senses_filtered(b, p)
    for i, s in enumerate(ss, 1):
        tags = tag_list(s)
        line = f"<b>{i}.</b> " if len(ss) > 1 else ""
        line += (f"<i>({esc(', '.join(tags))})</i> " if tags else "") + esc(s["gloss"])
        if s.get("vi"):
            line += f" → <b>{esc('; '.join(s['vi'][:4]))}</b>"
        out.append(f"<div>{line}</div>")
        out += [lean_quote(f"<i>{x}</i>") for x in examples_kept(s.get("examples"), p)]
        out += [lean_quote(f"<i>{esc(x['en'])}</i>" + (f" — {esc(x['vi'])}" if x.get("vi") else ""))
                for x in (s.get("vi_examples") or [])[: p.max_vi_examples]]
    hidden = len(b.get("senses") or []) - len(ss)
    if hidden > 0:
        out.append(f"<div><i>+{hidden} more {'sense' if hidden == 1 else 'senses'}</i></div>")
    bis = (b.get("examples_vi") or [])[: p.max_bi_examples]
    if bis:
        out.append("<div><b>Ví dụ:</b></div>")
        for x in bis:
            out.append(lean_quote(f"<i>{bold_example({'text': x['en'], 'bold': x['bold']})}</i>"))
            out.append(lean_quote(esc(x["vi"])))
    if b.get("vi_other"):
        out.append(f"<div><b>Also:</b> {esc(', '.join(b['vi_other'][:8]))}</div>")
    if b.get("synonyms"):
        out.append("<div><b>Synonyms:</b> " + esc(", ".join(b["synonyms"][: p.max_syn])) + "</div>")
    if b.get("antonyms"):
        out.append("<div><b>Antonyms:</b> " + esc(", ".join(b["antonyms"][: p.max_syn])) + "</div>")
    return "".join(out)


def lean_learner(e: dict) -> list[str]:
    out = ["<div><b><u>NGHĨA THÔNG DỤNG</u></b> <i>(AI)</i></div>"]
    for pos, ss in learner_groups(e):
        head = f"<b>{esc(pos.upper())}</b>"
        if VI_POS_LABEL.get(pos):
            head += f"  <i>{esc(VI_POS_LABEL[pos])}</i>"
        out.append(f"<div>{head}</div>")
        for i, s in enumerate(ss, 1):
            tags = " ".join(x for x in (s.get("grammar"), f"({s['label']})" if s.get("label") else "") if x)
            num = f"{i}. " if len(ss) > 1 else "• "
            out.append(f"<div><b>{num}{esc(s['vi'])}</b>" + (f" <i>{esc(tags)}</i>" if tags else "") + "</div>")
            out.append(lean_quote(esc(s["def"])))
            ex = s.get("ex")
            if ex:
                out.append(lean_quote(f"<i>{bold_example({'text': ex['en'], 'bold': ex.get('bold') or []})}</i>"))
                out.append(lean_quote(esc(ex["vi"])))
    out.append("<div><b><u>TOÀN BỘ NGHĨA</u></b></div>")
    return out


def render_lean(e: dict, p: Profile, lookup=None, digest: bool = True) -> str:
    fo = lean_form_of(e, lookup, p, digest)
    lead = prominent(e, lookup)
    out = [lean_header(e), fo if lead else ""]
    if e.get("learner"):
        out += lean_learner(e)
    blocks = content_blocks(e)
    level = (e.get("cefr") or {}).get("level")
    levels = {b["cefr"] for b in blocks if b.get("cefr")}
    show_cefr = len(levels) > 1 or bool(levels - {level})
    out += [lean_block(b, p, show_cefr) for b in blocks]
    if not lead:
        out.append(fo)
    if e.get("idioms"):
        out.append("<div><b><u>THÀNH NGỮ</u></b></div>")
        out += [lean_quote(f"• <b>{esc(i['phrase'])}</b>: {esc('; '.join(m['vi'] for m in i['meanings'][:3]))}")
                for i in e["idioms"][: p.max_idioms]]
    if e.get("collocations"):
        out.append("<div><b><u>COLLOCATIONS</u></b></div>")
        for pos, pats in e["collocations"].items():
            for label, items in pats.items():
                lab = label.replace("{w}", e["headword"])
                words = ", ".join(esc(x.get("show", x["w"])) for x in items[: p.max_collocates])
                out.append(lean_quote(f"<i>{esc(lab)}:</i> {words}"))
    if e.get("family"):
        fam = ", ".join(f"{esc(m['word'])} <i>{POS_ABBR.get(m['pos'], '')}</i>" for m in e["family"])
        out.append(f"<div><b>Word family:</b> {fam}</div>")
    ph = phrase_pool(e, p.max_phrases)
    if ph:
        out.append(f"<div><b><u>PHRASES</u></b></div>{lean_quote(esc(', '.join(ph)))}")
    return "".join(x for x in out if x)


def variant_heading(word: str, p: Profile) -> str:
    """Heading for a case variant (Love, LoVe) shown below the main entry (love) in the same article."""
    if p.rich:
        return (f'<div style="margin-top:1.1em;padding-top:.5em;border-top:1px solid {RULE};'
                f'font-weight:700;font-size:1.15em">{esc(word)}</div>')
    return f"<div><b>— {esc(word)} —</b></div>"  # set apart from "Ví dụ:" and POS labels, which are bold too


def render(e: dict, p: Profile, lookup=None) -> str:
    return render_rich(e, p, lookup) if p.rich else render_lean(e, p, lookup)
