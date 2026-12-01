"""Render canonical entries to HTML articles.

Two profiles:
  rich  full article for desktop readers (GoldenDict, KOReader…): inline-styled typography, bword:// links, all senses, etymology
  lean  article for small e-readers (CrossInk/CrossPoint): only tags its renderer supports
        (b i u small br p div ol ul li h4), no CSS, trimmed senses/examples
"""
from __future__ import annotations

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
    max_special_fields: int
    max_special_terms: int
    etymology: bool
    drop_rare_senses: bool


RICH = Profile("rich", True, 60, 2, 220, 40, 3, 8, 40, 40, 20, 12, True, False)
LEAN = Profile("lean", False, 8, 1, 140, 8, 1, 4, 10, 10, 2, 5, False, True)

RARE = {"obsolete", "archaic", "dated", "rare", "historical"}
TAG_LABEL = {
    "transitive": "tr.", "intransitive": "intr.", "ambitransitive": "tr./intr.", "ditransitive": "ditr.",
    "countable": "C", "uncountable": "U", "not-comparable": "not comparable", "plural-only": "plural only",
    "singular-only": "singular only", "New-Zealand": "NZ", "South-Africa": "S. Africa",
}
TAG_SKIP = {"comparable", "usually"}
FORM_LABEL = [("3sg", ""), ("ing", ""), ("past", "past"), ("pp", "pp"), ("plural", "pl."),
              ("comparative", "comp."), ("superlative", "sup.")]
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


def digest_parts(lemma: dict, p: Profile) -> tuple[str, str]:
    """Short Vietnamese + English summary of a lemma, shown in inflected-form articles."""
    vis, ens = [], []
    for b in lemma.get("pos") or []:
        for g in b.get("vi") or []:
            vis.extend(m["vi"] for m in g["meanings"][:2])
        ens.extend(s["gloss"] for s in (b.get("senses") or [])[:1])
    vi = "; ".join(vis[:3])
    en = ens[0] if ens else ""
    if not p.rich:
        vi = vi if len(vi) <= 90 else vi[:88].rsplit(" ", 1)[0] + "…"
        en = en if len(en) <= 110 else en[:108].rsplit(" ", 1)[0] + "…"
    return vi, en


def form_of_targets(e: dict, lookup):
    for k, fo in enumerate((e.get("form_of") or [])[:2]):
        lem = lookup(fo["lemma"]) if lookup else None
        if k and (not lem or lem["frequency"]["zipf"] < 3.0):
            continue  # second lemma only when it is a common word (skip e.g. Scots "rin" for "ran")
        tags = fo["tags"] if fo["tags"] not in ("inflection", "form") else "form"
        yield fo["lemma"], tags.replace(",", " "), lem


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


def a(word: str) -> str:
    return f'<a href="bword://{attr(word)}" style="color:{LINK};text-decoration:none">{esc(word)}</a>'


def links(words) -> str:
    return ", ".join(a(w) for w in words)


def badge(level: str) -> str:
    bg = CEFR_BG.get(level[:1], MUTED)
    return (f'<span title="CEFR level {level}" style="display:inline-block;font-size:.7em;font-weight:700;'
            f'line-height:1.45;padding:0 .42em;border-radius:3px;color:#fff;background:{bg};'
            f'vertical-align:.15em;letter-spacing:.03em">{level}</span>')


def hang(marker: str, body: str, w: float = 1.0, style: str = "") -> str:
    m = sp(marker, S_MARK.format(w=w))
    return f'<div style="{S_HANG.format(w=w)};{style}">{m}{body}</div>'


def row(label: str, body: str, style: str = "") -> str:
    return f'<div style="margin-top:.3em;{style}">{sp(label, S_LABEL)}{body}</div>'


def rich_header(e: dict) -> str:
    bits = []
    ipa = e.get("ipa") or {}
    uk, us = ipa.get("uk"), ipa.get("us")
    lab = f"color:{ACCENT};font-size:.72em;font-weight:700;letter-spacing:.05em;margin-right:.3em"
    if uk and us and uk != us:
        bits += [sp("UK", lab) + esc(uk), sp("US", lab) + esc(us)]
    elif uk or us:
        bits.append(esc(uk or us))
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
        line = sp(esc(tags) + " of", f"color:{MUTED};font-style:italic") + f" <b>{a(lemma)}</b>"
        if lem and lem.get("cefr"):
            line += " " + badge(lem["cefr"]["level"])
        if lem:
            vi, en = digest_parts(lem, RICH)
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
        body += " " + sp("→ " + esc(", ".join(s["vi"][:6])), f"color:{VI};font-weight:600")
    for x in examples_kept(s.get("examples"), p):
        body += hang("›", f"<i>{x}</i>", .8, f"color:{MUTED};margin-top:.1em")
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


def rich_block(b: dict, p: Profile, *, first: bool, show_cefr: bool, ety: str | None) -> str:
    head = sp(esc(b["pos"]), f"color:{ACCENT};font-weight:700;font-style:italic;font-size:1.08em")
    vi_pos = VI_POS_LABEL.get(b["pos"])
    if vi_pos:
        head += " " + sp(esc(vi_pos), f"color:{MUTED};font-style:italic")
    if show_cefr and b.get("cefr"):
        head += " " + badge(b["cefr"])
    fb = form_bits(b)
    if fb:
        forms = " · ".join((f"<i>{lab}</i> " if lab else "") + esc(v) for lab, v in fb)
        head += sp(forms, f"color:{MUTED};font-size:.88em;margin-left:.6em")
    out = [f'<div style="margin-bottom:.15em">{head}</div>', rich_vi_panel(b, p)]

    ss = senses_filtered(b, p)
    for i, s in enumerate(ss, 1):
        out.append(rich_sense(s, None if len(ss) == 1 else str(i), p))
    if b.get("vi_other"):
        out.append(row("also", sp(esc(", ".join(b["vi_other"][:10])), f"color:{VI}")))
    if b.get("synonyms"):
        out.append(row("Synonyms", links(b["synonyms"][: p.max_syn])))
    if b.get("antonyms"):
        out.append(row("Antonyms", links(b["antonyms"][: p.max_syn])))
    words = [d for d in b.get("derived") or [] if " " not in d]
    if words:
        out.append(row("Derived", links(words[:15])))
    if ety:
        out.append(row("Origin", sp(esc(ety), f"color:{MUTED}"), "font-size:.93em"))
    style = "" if first else f"margin-top:.75em;padding-top:.55em;border-top:1px solid {RULE}"
    return f'<div style="{style}">{"".join(x for x in out if x)}</div>'


def render_rich(e: dict, p: Profile, lookup=None) -> str:
    out = [rich_header(e), rich_form_of(e, lookup)]
    blocks = e.get("pos") or []
    level = (e.get("cefr") or {}).get("level")
    levels = {b["cefr"] for b in blocks if b.get("cefr")}
    show_cefr = len(levels) > 1 or bool(levels - {level})

    etys = [b.get("etymology") for b in blocks] if p.etymology else []
    distinct = list(dict.fromkeys(x for x in etys if x))
    seen = set()
    for i, b in enumerate(blocks):
        ety = None
        if len(distinct) > 1 and etys[i] and etys[i] not in seen:
            ety = etys[i]
            seen.add(ety)
        out.append(rich_block(b, p, first=i == 0, show_cefr=show_cefr, ety=ety))

    tail = []
    if e.get("idioms"):
        items = "".join(
            hang("•", f"<b>{esc(i['phrase'])}</b> " + sp(esc("; ".join(m["vi"] for m in i["meanings"][:3])), f"color:{VI}"), .9)
            for i in e["idioms"][: p.max_idioms])
        tail.append(row("Thành ngữ", "") + items)
    ph = phrase_pool(e, p.max_phrases)
    if ph:
        tail.append(row("Phrases", links(ph)))
    if len(distinct) == 1:
        tail.append(row("Origin", sp(esc(distinct[0]), f"color:{MUTED}"), "font-size:.93em"))
    if e.get("specialist"):
        items = "".join(
            hang("•", sp(esc(sec["field"]), f"color:{MUTED};font-style:italic") + "  " + esc(", ".join(sec["terms"][: p.max_special_terms])), .9)
            for sec in e["specialist"][: p.max_special_fields])
        tail.append(row("Chuyên ngành", "") + items)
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
    ipa = e.get("ipa") or {}
    uk, us = ipa.get("uk"), ipa.get("us")
    if uk and us and uk != us:
        lines.append(f"<b>UK</b> {esc(uk)}  <b>US</b> {esc(us)}")
    elif uk or us:
        lines.append(esc(uk or us))
    meta = []
    if e.get("cefr"):
        meta.append(f"<b>{e['cefr']['level']}</b>")
    band = (e.get("frequency") or {}).get("band")
    if band:
        meta.append(FREQ_WORD[band])
    if meta:
        lines.append(" · ".join(meta))
    return "".join(f"<div>{x}</div>" for x in lines)


def lean_form_of(e: dict, lookup, p: Profile) -> str:
    out = []
    for lemma, tags, lem in form_of_targets(e, lookup):
        line = f"→ <i>{esc(tags)} of</i> <b>{esc(lemma)}</b>"
        if lem and lem.get("cefr"):
            line += f" · <b>{lem['cefr']['level']}</b>"
        out.append(f"<div>{line}</div>")
        if lem:
            vi, en = digest_parts(lem, p)
            if vi:
                out.append(lean_quote("• " + esc(vi)))
            if en:
                out.append(lean_quote(f"<i>{esc(en)}</i>"))
    return "".join(out)


def lean_block(b: dict, p: Profile, show_cefr: bool) -> str:
    head = f"<b><u>{esc(b['pos'].upper())}</u></b>"
    if VI_POS_LABEL.get(b["pos"]):
        head += f"  <i>{esc(VI_POS_LABEL[b['pos']])}</i>"
    if show_cefr and b.get("cefr"):
        head += f" · <b>{b['cefr']}</b>"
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
            line += f" → <b>{esc(', '.join(s['vi'][:4]))}</b>"
        out.append(f"<div>{line}</div>")
        out += [lean_quote(f"<i>{x}</i>") for x in examples_kept(s.get("examples"), p)]
    hidden = len(b.get("senses") or []) - len(ss)
    if hidden > 0:
        out.append(f"<div><i>+{hidden} more {'sense' if hidden == 1 else 'senses'}</i></div>")
    if b.get("vi_other"):
        out.append(f"<div><b>Also:</b> {esc(', '.join(b['vi_other'][:8]))}</div>")
    if b.get("synonyms"):
        out.append("<div><b>Synonyms:</b> " + esc(", ".join(b["synonyms"][: p.max_syn])) + "</div>")
    if b.get("antonyms"):
        out.append("<div><b>Antonyms:</b> " + esc(", ".join(b["antonyms"][: p.max_syn])) + "</div>")
    return "".join(out)


def render_lean(e: dict, p: Profile, lookup=None) -> str:
    out = [lean_header(e), lean_form_of(e, lookup, p)]
    blocks = e.get("pos") or []
    level = (e.get("cefr") or {}).get("level")
    levels = {b["cefr"] for b in blocks if b.get("cefr")}
    show_cefr = len(levels) > 1 or bool(levels - {level})
    out += [lean_block(b, p, show_cefr) for b in blocks]
    if e.get("idioms"):
        out.append("<div><b><u>THÀNH NGỮ</u></b></div>")
        out += [lean_quote(f"• <b>{esc(i['phrase'])}</b>: {esc('; '.join(m['vi'] for m in i['meanings'][:3]))}")
                for i in e["idioms"][: p.max_idioms]]
    ph = phrase_pool(e, p.max_phrases)
    if ph:
        out.append(f"<div><b><u>PHRASES</u></b></div>{lean_quote(esc(', '.join(ph)))}")
    if e.get("specialist"):
        out.append("<div><b><u>CHUYÊN NGÀNH</u></b></div>")
        out += [lean_quote(f"• <i>{esc(s['field'])}:</i> {esc(', '.join(s['terms'][: p.max_special_terms]))}")
                for s in e["specialist"][: p.max_special_fields]]
    return "".join(x for x in out if x)


def render(e: dict, p: Profile, lookup=None) -> str:
    return render_rich(e, p, lookup) if p.rich else render_lean(e, p, lookup)
