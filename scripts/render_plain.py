"""Plain-text articles for Xteink's stock firmware (XTOS Licorice) and its Dictionary mini app.

The app cannot read a StarDict dictionary directly: its converter (stardict2shards.py, or the same code on the app's
tools page) turns each article into one line of plain text, cuts it at 1,500 characters, and splits the dictionary
into ~200 KB files, of which the app's folder holds 512. So an article here is a list of text lines, written to fit
the character budget whole: detail is given up in steps (the full Wiktionary/FVDP senses first, then collocations,
then the learner layer's examples) and the converter never has to cut one mid-sentence.

The app shows the text in three sizes with no bold or italics, and indents three kinds of line:
  "• "  16 px   Vietnamese meanings
  "→ "  24 px   a translation of the line above, or the word an inflection belongs to
  "“"   24 px   an example
Lines are written into the StarDict article as <div>s (sametypesequence=h), because the converter unwraps the
line breaks of plain-text (m) articles.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from common import VI_POS_LABEL
from render import (FREQ_WORD, LEAN, content_blocks, digest_is_ai, digest_parts, esc, form_bits, form_of_targets,
                    form_pos, LABEL_POS, learner_groups, prominent, relation, senses_filtered, tag_list)

MAX_CHARS = 1500  # stardict2shards.py --max-def default: longer articles are cut there


@dataclass(frozen=True)
class Detail:
    learner_examples: int = 99   # learner senses (per part of speech) that keep their example
    full: str = "all"            # the Wiktionary/FVDP senses: all | short | none (none only when a learner layer exists)
    vi_meanings: int = 8
    senses: int = 8
    sense_examples: int = 1
    bi_examples: int = 2
    collocates: int = 4          # words per collocation pattern; 0 drops the section
    idioms: int = 8
    family: bool = True
    variants: bool = True        # case variants (Bank under bank)


LADDER = [
    Detail(),
    Detail(vi_meanings=6, senses=6, sense_examples=0, bi_examples=1, collocates=3, idioms=5),
    Detail(full="short", vi_meanings=4, senses=4, sense_examples=0, bi_examples=0, collocates=3, idioms=3),
    Detail(full="none", vi_meanings=3, senses=3, sense_examples=0, bi_examples=0, collocates=2, idioms=2, variants=False),
    Detail(full="none", learner_examples=2, vi_meanings=3, senses=3, sense_examples=0, bi_examples=0, collocates=0,
           idioms=0, family=False, variants=False),
    Detail(full="none", learner_examples=1, vi_meanings=2, senses=2, sense_examples=0, bi_examples=0, collocates=0,
           idioms=0, family=False, variants=False),
    Detail(full="none", learner_examples=0, vi_meanings=2, senses=2, sense_examples=0, bi_examples=0, collocates=0,
           idioms=0, family=False, variants=False),
]


def clean(s: str) -> str:
    """One line of text as the converter will leave it: no line breaks or tabs, single spaces."""
    return re.sub(r"\s+", " ", s or "").strip()


def size(lines: list[str]) -> int:
    return len("\n".join(lines))


def to_html(lines: list[str]) -> str:
    return "".join(f"<div>{esc(x)}</div>" for x in lines if x)


def ipa_line(ipa: dict) -> str:
    uk, us = (ipa or {}).get("uk"), (ipa or {}).get("us")
    if uk and us and uk != us:
        return f"UK {uk}  US {us}"
    return uk or us or ""


def header(e: dict) -> list[str]:
    out = []
    per_block = [ipa_line(b["ipa"]) for b in e.get("pos") or [] if b.get("ipa")]
    if per_block:
        # a heteronym (lead /lɛd/, /ˈliːd/): every pronunciation up here, since the blocks that carry them are the
        # first thing a long article gives up
        out.append(" · ".join(dict.fromkeys(x for x in per_block if x)))
    elif ipa_line(e.get("ipa")):
        out.append(ipa_line(e["ipa"]))
    meta = []
    if e.get("cefr"):
        meta.append(e["cefr"]["level"])
    band = (e.get("frequency") or {}).get("band")
    if band:
        meta.append(FREQ_WORD[band])
    if meta:
        out.append(" · ".join(meta))
    return out


def pos_head(pos: str, extra: list[str] = ()) -> str:
    head = pos.upper() + (f" {VI_POS_LABEL[pos]}" if VI_POS_LABEL.get(pos) else "")
    return " · ".join([head, *[x for x in extra if x]])


def example(en: str, vi: str | None) -> list[str]:
    return [f"“{clean(en)}”"] + ([f"→ {clean(vi)}"] if vi else [])


def form_lines(e: dict, lookup) -> list[str]:
    """"→ past of go · A1" and the lemma's meaning in a line or two, for each word this one is a form of."""
    out = []
    for lemma, tags, lem in form_of_targets(e, lookup):
        out += pointer(lemma, tags, lem, form_pos(e), e["headword"], lookup)
    return out


def pointer(lemma: str, tags: str, lem: dict | None, pos: set | None, form: str, lookup) -> list[str]:
    line = f"→ {relation(tags)} {lemma}" if tags else f"→ {lemma}"
    if lem and lem.get("cefr"):
        line += f" · {lem['cefr']['level']}"
    out = [line]
    if lem:
        want = None if tags in LABEL_POS or " / " in (tags or "") else pos
        vi, en = digest_parts(lem, LEAN, tags, want, form, lookup)
        if vi:
            out.append("• " + clean(vi) + (" (AI)" if digest_is_ai(lem, tags, want) else ""))
        if en:
            out.append(clean(en))
    return out


def learner(e: dict, d: Detail) -> list[str]:
    out = ["NGHĨA THÔNG DỤNG (AI)"]
    for pos, ss in learner_groups(e):
        out.append(pos_head(pos))
        for i, s in enumerate(ss, 1):
            tags = " ".join(x for x in (s.get("grammar"), f"({s['label']})" if s.get("label") else "") if x)
            out.append(clean(f"{i}. {s['vi']}" if len(ss) > 1 else f"• {s['vi']}") + (f" {clean(tags)}" if tags else ""))
            out.append(clean(s["def"]))
            if s.get("ex") and i <= d.learner_examples:
                out += example(s["ex"]["en"], s["ex"].get("vi"))
    return out


def block(b: dict, d: Detail, show_cefr: bool) -> list[str]:
    extra = [b["cefr"] if show_cefr and b.get("cefr") else "", ipa_line(b.get("ipa"))]
    extra.append(", ".join(f"{lab} {v}" if lab else v for lab, v in form_bits(b)))
    out = [pos_head(b["pos"], extra)]
    n = 0
    for g in b.get("vi") or []:
        for m in g["meanings"]:
            if n >= d.vi_meanings:
                break
            n += 1
            out.append("• " + clean(m["vi"]))
            if d.full == "all":
                for ex in (m.get("examples") or [])[:1]:
                    out += example(ex["en"], ex.get("vi"))
    ss = senses_filtered(b, replace(LEAN, max_senses=d.senses))
    for i, s in enumerate(ss, 1):
        tags = tag_list(s)
        line = (f"{i}. " if len(ss) > 1 else "") + (f"({', '.join(tags)}) " if tags else "") + clean(s["gloss"])
        if s.get("vi"):
            line += " → " + "; ".join(s["vi"][:4])
        out.append(clean(line))
        for ex in [x for x in s.get("examples") or [] if len(x["text"]) <= 140][: d.sense_examples]:
            out += example(ex["text"], ex.get("translation"))
    hidden = len(b.get("senses") or []) - len(ss)
    if hidden > 0 and d.full == "all":
        out.append(f"+{hidden} more {'sense' if hidden == 1 else 'senses'}")
    for x in (b.get("examples_vi") or [])[: d.bi_examples]:
        out += example(x["en"], x["vi"])
    if d.full == "all":
        if b.get("synonyms"):
            out.append("Synonyms: " + ", ".join(b["synonyms"][:4]))
        if b.get("antonyms"):
            out.append("Antonyms: " + ", ".join(b["antonyms"][:4]))
    return out if len(out) > 1 else []


def article(e: dict, lookup, d: Detail, forms: bool = True) -> list[str]:
    fo = form_lines(e, lookup) if forms and e.get("form_of") else []
    lead = bool(fo) and prominent(e, lookup)
    out = header(e) + (fo if lead else [])
    if e.get("learner"):
        out += learner(e, d)
    blocks = content_blocks(e)
    level = (e.get("cefr") or {}).get("level")
    levels = {b["cefr"] for b in blocks if b.get("cefr")}
    show_cefr = len(levels) > 1 or bool(levels - {level})
    if not (e.get("learner") and d.full == "none"):
        body = [x for b in blocks for x in block(b, d, show_cefr)]
        if body and e.get("learner"):
            body.insert(0, "TOÀN BỘ NGHĨA")
        out += body
    if not lead:
        out += fo
    if e.get("idioms") and d.idioms:
        out.append("THÀNH NGỮ")
        out += [clean(f"• {i['phrase']}: " + "; ".join(m["vi"] for m in i["meanings"][:2]))
                for i in e["idioms"][: d.idioms]]
    if e.get("collocations") and d.collocates:
        out.append("COLLOCATIONS")
        for pats in e["collocations"].values():
            for label, items in pats.items():
                words = ", ".join(x.get("show", x["w"]) for x in items[: d.collocates])
                out.append(clean(f"{label.replace('{w}', e['headword'])}: {words}"))
    if e.get("family") and d.family:
        out.append("Word family: " + ", ".join(m["word"] for m in e["family"]))
    return [x for x in out if x]


def fit(render_at, budget: int = MAX_CHARS) -> tuple[list[str], int]:
    """The first step of LADDER at which the article fits the budget; past the last one, its lines up to the budget
    and a closing "…". Returns (lines, step)."""
    for step, d in enumerate(LADDER):
        lines = render_at(d)
        if size(lines) <= budget:
            return lines, step
    out = []
    for x in lines:
        if size(out + [x, "…"]) > budget:
            break
        out.append(x)
    return out + ["…"], len(LADDER)


def entry_lines(e: dict, lookup, variants: list[dict] = (), budget: int = MAX_CHARS) -> tuple[list[str], int]:
    """An entry and, when there is room, its case variants below it (Bank under bank)."""
    lines, step = fit(lambda d: article(e, lookup, d), budget)
    for v in variants:
        room = budget - size(lines) - 1
        if room < 200 or not LADDER[min(step, len(LADDER) - 1)].variants:
            break
        more, _ = fit(lambda d: [f"— {v['headword']} —"] + article(v, lookup, d), room)
        if more[-1] == "…":
            break
        lines = lines + more
    return lines, step


def stub_lines(form: str, lemma: str, tags: str, lem: dict, lookup, ipa: dict | None = None) -> list[str]:
    """A form that is only an inflection or spelling of another word: what it is and what that word means."""
    return [x for x in [ipa_line(ipa)] if x] + pointer(lemma, tags, lem, None, form, lookup)
