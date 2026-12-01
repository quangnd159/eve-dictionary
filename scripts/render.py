"""Render canonical entries to HTML articles.

Two profiles:
  goldendict  rich article: colours, links (bword://), all senses, etymology
  crossink    lean article for the ESP32 e-reader: only tags its renderer supports
              (b i u small br p div ol ul li), no CSS, trimmed senses/examples, ASCII-safe badges
"""
from __future__ import annotations

from dataclasses import dataclass
from html import escape as _esc

from common import VI_POS_LABEL


def esc(s: str) -> str:
    return _esc(s, quote=False)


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


GOLDENDICT = Profile("goldendict", True, 60, 2, 220, 40, 3, 8, 40, 40, 20, 12, True, False)
CROSSINK = Profile("crossink", False, 8, 1, 140, 8, 1, 4, 15, 10, 2, 5, False, True)

RARE = {"obsolete", "archaic", "dated", "rare", "historical"}
TAG_LABEL = {
    "transitive": "tr.", "intransitive": "intr.", "ambitransitive": "tr./intr.", "ditransitive": "ditr.",
    "countable": "C", "uncountable": "U", "not-comparable": "not comparable", "plural-only": "plural only",
    "singular-only": "singular only", "New-Zealand": "NZ", "South-Africa": "S. Africa",
}
TAG_SKIP = {"comparable", "usually"}
FORM_LABEL = [("3sg", ""), ("ing", ""), ("past", "past"), ("pp", "pp"), ("plural", "pl."),
              ("comparative", "comp."), ("superlative", "sup.")]
POS_EN = {"proper noun": "proper noun"}

C_POS = "#8a2be2"
C_VI = "#b03a00"
C_MUTED = "#666"
C_EX = "#2f4f4f"
C_BADGE = "#0b6e4f"


def link(word: str, p: Profile) -> str:
    if p.rich:
        return f'<a href="bword://{_esc(word, quote=True)}">{esc(word)}</a>'
    return esc(word)


def span(text: str, color: str, p: Profile, extra: str = "") -> str:
    if p.rich:
        return f'<span style="color:{color};{extra}">{text}</span>'
    return text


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


def tag_str(sense: dict, p: Profile) -> str:
    tags = [TAG_LABEL.get(t, t.replace("-", " ")) for t in sense.get("tags", []) if t not in TAG_SKIP]
    tags += [t.replace("-", " ") for t in sense.get("topics", [])[:2]]
    if not tags:
        return ""
    return span(f"<i>({esc(', '.join(tags))})</i>", C_MUTED, p) + " "


def stars(band: int | None, p: Profile) -> str:
    if not band:
        return ""
    if p.rich:
        return span("★" * band + "☆" * (5 - band), "#c90", p, "letter-spacing:1px")
    return f"freq {band}/5"


def header(e: dict, p: Profile) -> str:
    bits = []
    ipa = e.get("ipa") or {}
    uk, us = ipa.get("uk"), ipa.get("us")
    if uk and us and uk == us:
        bits.append(esc(uk))
    else:
        if uk:
            bits.append(f"UK {esc(uk)}")
        if us:
            bits.append(f"US {esc(us)}")
    c = e.get("cefr")
    if c:
        lvl = c["level"]
        bits.append(span(f"<b>CEFR {lvl}</b>", C_BADGE, p) if p.rich else f"<b>[{lvl}]</b>")
    f = e.get("frequency") or {}
    st = stars(f.get("band"), p)
    if st:
        bits.append(st)
    if e.get("hyphenation") and p.rich:
        bits.append(span(esc(e["hyphenation"]), C_MUTED, p))
    return " · ".join(bits)


def senses_filtered(block: dict, p: Profile) -> list:
    ss = block.get("senses") or []
    if p.drop_rare_senses:
        common = [s for s in ss if not RARE & set(s.get("tags", []))]
        if len(common) >= 2 or (common and len(ss) > 3):
            ss = common
    return ss[: p.max_senses]


def render_examples(exs, p: Profile) -> str:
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
    if not out:
        return ""
    if p.rich:
        return "".join(f'<div style="color:{C_EX};margin-left:1.2em">▸ <i>{x}</i></div>' for x in out)
    return "".join(f"<br><i>e.g. {x}</i>" for x in out)


def render_vi_groups(block: dict, p: Profile, compact_label: bool) -> str:
    groups = block.get("vi") or []
    if not groups:
        return ""
    parts = []
    n = 0
    for g in groups:
        items = []
        for m in g["meanings"]:
            if n >= p.max_vi_meanings:
                break
            n += 1
            li = span(esc(m["vi"]), C_VI, p)
            exs = (m.get("examples") or [])[: p.max_vi_examples]
            for ex in exs:
                exl = f"<i>{esc(ex['en'])}</i>" + (f" — {esc(ex['vi'])}" if ex.get("vi") else "")
                li += (f'<div style="color:{C_EX};margin-left:1em">▸ {exl}</div>' if p.rich else f"<br>{exl}")
            items.append(f"<li>{li}</li>")
        if not items:
            continue
        label = g.get("pos_vi")
        lab = ""
        if label and not compact_label:
            lab = span(f"<i>{esc(label)}</i>", C_MUTED, p)
        title = ("🇻🇳 " if p.rich else "") + "<b>Nghĩa tiếng Việt</b>" + (f" ({lab})" if lab else "")
        parts.append(f"<div>{title}</div><ul>{''.join(items)}</ul>")
    return "".join(parts)


def render_block(block: dict, p: Profile) -> str:
    pos = block["pos"]
    vi_pos = VI_POS_LABEL.get(pos, "")
    head = f"<b>{esc(pos.upper() if not p.rich else pos)}</b>"
    if vi_pos:
        head += f" ({esc(vi_pos)})"
    if p.rich:
        head = span(f"<i>{head}</i>", C_POS, p, "font-size:110%")
    if block.get("cefr") and p.rich:
        head += " " + span(f"<small><b>[{block['cefr']}]</b></small>", C_BADGE, p)
    elif block.get("cefr"):
        head += f" [{block['cefr']}]"
    forms = block.get("forms") or {}
    fl = [f"{lab + ' ' if lab else ''}{esc(forms[k])}" for k, lab in FORM_LABEL if k in forms]
    if fl:
        head += " " + span(f"<small>— {', '.join(fl)}</small>", C_MUTED, p)
    out = [f"<div>{head}</div>" if p.rich else f"<h4>{head}</h4>"]

    out.append(render_vi_groups(block, p, compact_label=False))

    ss = senses_filtered(block, p)
    if ss:
        lis = []
        for s in ss:
            g = esc(s["gloss"])
            if p.rich and s.get("parent") and s["parent"] != s["gloss"]:
                g = span(f"<small>{esc(s['parent'])} ›</small>", C_MUTED, p) + " " + g
            li = tag_str(s, p) + g
            if s.get("vi"):
                li += " " + span(f"<b>→ {esc(', '.join(s['vi'][:6]))}</b>", C_VI, p)
            li += render_examples(s.get("examples"), p)
            if p.rich and (s.get("synonyms") or s.get("antonyms")):
                bits = []
                if s.get("synonyms"):
                    bits.append("≈ " + ", ".join(link(w, p) for w in s["synonyms"][: p.max_syn]))
                if s.get("antonyms"):
                    bits.append("≠ " + ", ".join(link(w, p) for w in s["antonyms"][: p.max_syn]))
                li += f'<div style="margin-left:1.2em"><small>{" · ".join(bits)}</small></div>'
            lis.append(f"<li>{li}</li>")
        if len(block.get("senses") or []) > len(ss) and not p.rich:
            lis.append(f"<li><i>(+{len(block['senses']) - len(ss)} more senses)</i></li>")
        out.append(f"<ol>{''.join(lis)}</ol>")

    if block.get("vi_other"):
        out.append("<div>" + span(f"Wiktionary: <b>{esc(', '.join(block['vi_other'][:10]))}</b>", C_VI, p) + "</div>")

    extra = []
    syn, ant = block.get("synonyms") or [], block.get("antonyms") or []
    if syn:
        extra.append("<b>Synonyms:</b> " + ", ".join(link(w, p) for w in syn[: p.max_syn]))
    if ant:
        extra.append("<b>Antonyms:</b> " + ", ".join(link(w, p) for w in ant[: p.max_syn]))
    if p.rich and block.get("derived"):
        extra.append("<b>Derived:</b> " + ", ".join(link(w, p) for w in block["derived"][:20]))
    if p.etymology and block.get("etymology"):
        extra.append(span("<b>Etymology:</b> " + esc(block["etymology"]), C_MUTED, p, "font-size:90%"))
    if extra:
        out.append("".join(f"<div>{x}</div>" for x in extra))
    return "".join(x for x in out if x)


def digest(lemma: dict, p: Profile) -> str:
    """Short summary of a lemma shown inside an inflected-form article (e.g. 'ran' -> 'run')."""
    vis, ens = [], []
    for b in lemma.get("pos") or []:
        for g in b.get("vi") or []:
            vis.extend(m["vi"] for m in g["meanings"][:2])
        ens.extend(s["gloss"] for s in (b.get("senses") or [])[:1])
    out = ""
    vi = "; ".join(vis[:3])
    en = ens[0] if ens else ""
    if not p.rich:
        vi = vi if len(vi) <= 90 else vi[:88].rsplit(" ", 1)[0] + "…"
        en = en if len(en) <= 110 else en[:108].rsplit(" ", 1)[0] + "…"
    if vi:
        out += span(esc(vi), C_VI, p)
    if en:
        out += (" — " if out else "") + esc(en)
    return out


def render(e: dict, p: Profile, lookup=None) -> str:
    out = []
    h = header(e, p)
    if h:
        out.append(f"<div>{h}</div>")
    for k, fo in enumerate((e.get("form_of") or [])[:2]):
        lem = lookup(fo["lemma"]) if lookup else None
        if k and (not lem or lem["frequency"]["zipf"] < 3.0):
            continue  # second lemma only when it is a common word (skip e.g. Scots "rin" for "ran")
        tags = fo["tags"] if fo["tags"] not in ("inflection", "form") else "form"
        line = f"→ {esc(tags.replace(',', ' '))} of <b>{link(fo['lemma'], p)}</b>"
        if lem and lem.get("cefr"):
            line += f" [{lem['cefr']['level']}]"
        if lem:
            d = digest(lem, p)
            if d:
                line += ": " + d
        out.append(f"<div>{line}</div>")
    for b in e.get("pos") or []:
        out.append(render_block(b, p))
    if e.get("idioms"):
        lis = []
        for idm in e["idioms"][: p.max_idioms]:
            ms = "; ".join(m["vi"] for m in idm["meanings"][:3])
            lis.append(f"<li><b>{esc(idm['phrase'])}</b>: {span(esc(ms), C_VI, p)}</li>")
        out.append(f"<div><b>Thành ngữ / Idioms</b></div><ul>{''.join(lis)}</ul>")
    if e.get("phrases"):
        ph = e["phrases"][: p.max_phrases]
        out.append("<div><b>Phrases:</b> " + ", ".join(link(x, p) for x in ph) + "</div>")
    if e.get("specialist"):
        lis = []
        for sec in e["specialist"][: p.max_special_fields]:
            lis.append(f"<li><i>{esc(sec['field'])}</i>: {esc(', '.join(sec['terms'][: p.max_special_terms]))}</li>")
        out.append(f"<div><b>Chuyên ngành</b></div><ul>{''.join(lis)}</ul>")
    if p.rich:
        out.append(span(f"<small>Sources: {esc(', '.join(e.get('sources', [])))}</small>", "#999", p))
    return "".join(out)
