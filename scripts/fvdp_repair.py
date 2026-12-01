"""Repair the two stretches of FVDP whose text lost three letters, and drop cut-off article endings.

In the older-format articles (with a pronunciation line, "*  danh từ") from *unquailing* to *uxoriousness*
and from *web-winged* to *wizardry*, every "ả" and "ơ" was deleted and every "ã" became a space, along with
the IPA symbols: *unscented* "không có hưng thm" (hương thơm), *wide* "rộng r i" (rộng rãi), *usual* "muộn
hn" (hơn). These are 1,433 articles, most of them common words (up, use, white, which, with, wide).

Each Vietnamese line is restored with a syllable bigram model of the rest of FVDP: every syllable may take
back one "ả" or "ơ" (or be a lost "ả"/"ơ" on its own), and every space may be a lost "ã". A line is kept only
when the best reading beats every other reading by MARGIN (log-probability). Simulated on 4,000 clean FVDP
lines damaged the same way, this keeps 86% of the damaged lines with 0.10% of kept lines wrong (mostly
transliterated names); in the real stretches it repairs 647 lines, keeps 3,750 of 3,911 and drops the rest.

Separately, in all of FVDP:
- some articles end in the middle of a syllable (the source lost the last letter): *gamekeeper* "…săn trộm
  th", *lawn-mower* "máy xén c". Such a final line is dropped;
- 45 Vietnamese lines are wrapped onto a second line, which the parser used to drop ("anh ta ở lại đây sáu" /
  "tháng, trong thời gian đó…" on *which*), or read as a meaning of its own (*unsettled* "(người)"). They are
  joined back; a line that starts a new meaning without its "- " (after "*  danh từ", or "(nghĩa bóng) …")
  gets one.
"""
from __future__ import annotations

import collections
import math
import re
import unicodedata

DAMAGED = [("unquailing", "uxoriousness"), ("web-winged", "wizardry")]
MARGIN = 4.0
OLD_FORMAT = re.compile(r"^\*  ", re.M)
VIET = re.compile(r"[à-ỹđăâêôơư]", re.I)
VOWEL = re.compile(r"[aăâeêioôơuưyà-ỹ]", re.I)
SYL = re.compile(r"([^\W\d_]+)")
ONSETS = {"tr", "th", "nh", "ng", "kh", "ch", "ph", "gi", "qu"}


def _main(text: str) -> str:
    return text.split("@Chuyên ngành")[0]


def _vi(line: str) -> str | None:
    """the Vietnamese part of a meaning ("- …") or example ("=english+ vietnamese") line"""
    if line.startswith("- "):
        return line[2:]
    if line.startswith("=") and "+" in line:
        return line.split("+", 1)[1].strip()
    return None


class Repairer:
    def __init__(self, articles: list[tuple[str, str]]):
        pos = {w: k for k, (w, _) in enumerate(articles)}
        self.damaged = set()
        for a, b in DAMAGED:
            self.damaged |= {k for k in range(pos[a], pos[b] + 1)
                             if OLD_FORMAT.search(_main(articles[k][1])) and VIET.search(_main(articles[k][1]))}
        uni, bi = collections.Counter(), collections.Counter()
        for k, (_, t) in enumerate(articles):
            if k in self.damaged:
                continue
            for line in t.split("\n"):
                v = _vi(line) or (line[1:] if line.startswith("-") else None)
                if v:
                    toks = [s.lower() for s in SYL.findall(v)]
                    uni.update(toks)
                    bi.update(zip(["<s>"] + toks, toks))
        self.uni, self.bi, self.n = uni, bi, sum(uni.values())
        self.vocab = {t for t, c in uni.items() if c >= 2}

    # --- language model -------------------------------------------------------------------------------
    def _lp(self, prev: str, w: str) -> float:
        if w.startswith("<unk:"):
            return math.log(0.5 / self.n) - 2
        b = self.bi[(prev, w)]
        if b:
            return math.log(b / (self.uni[prev] if prev in self.uni else self.n))
        return math.log(0.4 * self.uni[w] / self.n)

    def _syllables(self, s: str) -> set[str]:
        lo = s.lower()
        out = {lo} & self.vocab
        for p in range(len(lo) + 1):
            for ch in "ảơ":
                c = lo[:p] + ch + lo[p:]
                if c in self.vocab:
                    out.add(c)
        return out

    def _options(self, raw: str, joined: bool) -> list[tuple[str, list[str], float]]:
        """readings of one space-separated piece (or two pieces joined by a lost "ã"): (text, syllables, penalty)"""
        lost = [(c, [c], -1.0) for c in ("ả", "ơ") if c in self.vocab]
        if raw == "":                                   # double space: a lost "ã" or a lost lone syllable
            return [] if joined else [("", [], -6.0)] + lost
        parts = SYL.split(raw)
        if len(parts) == 1:                             # punctuation only: may follow a lost lone syllable
            if joined:
                return []
            pen = -6.0 if re.match(r"[,;:.!?)]", raw) else 0.0
            return [(raw, [], pen)] + [(c + raw, cs, p) for c, cs, p in lost]
        combos = [("", [], 0.0)]
        for k, p in enumerate(parts):
            if k % 2 == 0:
                combos = [(t + p, cs, pen) for t, cs, pen in combos]
                continue
            cands = self._syllables(p)
            if not cands:
                if joined:
                    return []
                combos = [(t + p, cs + [f"<unk:{p}>"], pen) for t, cs, pen in combos]
                continue
            combos = [(t + (c[0].upper() + c[1:] if p[:1].isupper() else c), cs + [c], pen)
                      for t, cs, pen in combos for c in cands][:64]
        return combos

    def repair(self, s: str, beam: int = 12) -> tuple[str, float]:
        """best reading of a damaged line and its margin over the next-best reading (-1 when it failed)"""
        pieces = s.split(" ")
        n = len(pieces)
        nodes = collections.defaultdict(list)
        for i in range(n):
            nodes[i] += [(i + 1, *o) for o in self._options(pieces[i], False)]
            if i + 1 < n:
                nodes[i] += [(i + 2, *o) for o in self._options(pieces[i] + "ã" + pieces[i + 1], True)]
        at = collections.defaultdict(list)
        at[0] = [(0.0, "<s>", ())]
        for i in range(n):
            best = {}
            for h in at[i]:
                if h[2] not in best or h[0] > best[h[2]][0]:
                    best[h[2]] = h
            for sc, prev, outs in sorted(best.values(), key=lambda h: -h[0])[:beam]:
                for j, text, syls, pen in nodes[i]:
                    d, p = 0.0, prev
                    for c in syls:
                        d += self._lp(p, c)
                        p = "<s>" if c.startswith("<unk:") else c
                    at[j].append((sc + pen + d, p, outs + ((text, tuple(syls)),)))
        fin = {}
        for sc, _, outs in at[n]:
            text = " ".join(t for t, _ in outs)
            if text not in fin or sc > fin[text][0]:
                fin[text] = (sc, [c for _, cs in outs for c in cs])
        if not fin:
            return s, -1.0
        ranked = sorted(fin.items(), key=lambda x: -x[1][0])
        text, (sc, syls) = ranked[0]
        margin = sc - ranked[1][1][0] if len(ranked) > 1 else 99.0
        for c in syls:
            # A leftover syllable that cannot exist means the repair failed ("hn", "qun", "gii"). A rare but
            # possible one is just rare ("nguậy" in ngọ nguậy): a damaged syllable would have had its original
            # among the candidates.
            if c.startswith("<unk:"):
                u = c[5:-1].lower()
                if not VOWEL.search(u) or u in ONSETS or re.fullmatch(r"qu[^aăâeêioôơuưyà-ỹ]*|gii\w*", u):
                    margin = -1.0
        return text, margin

    # --- articles -------------------------------------------------------------------------------------
    def _unwrap(self, lines: list[str]) -> list[str]:
        out: list[str] = []
        for line in lines:
            s = line.strip()
            prev = out[-1] if out else ""
            if not (s and prev[:1] in ("-", "=", "*") and s[0] not in "@*-=!+/" and not s.startswith("Xem")
                    and VIET.search(s) and not re.search(r"/[^/ ]+/|\d", s)):
                out.append(line)
                continue
            if prev.startswith("*") or (s.startswith("(") and not re.fullmatch(r"\([^()]*\)[.;,]?", s)):
                out.append("- " + s)                    # a new meaning that lost its "- "
                continue
            a, b = re.search(r"(\w*)$", prev).group(1), re.match(r"\w*", s).group(0)
            glue = "" if a and b and (a + b).lower() in self.vocab and not \
                ({a.lower(), b.lower()} <= self.vocab) else " "
            out[-1] = prev.rstrip() + glue + s
        return out

    def fix(self, k: int, text: str) -> str:
        main, sep, rest = text.partition("@Chuyên ngành")
        lines = self._unwrap(main.rstrip("\n").split("\n"))
        # an article cut off mid-syllable: drop its last line
        last = unicodedata.normalize("NFC", lines[-1].strip()) if lines else ""
        m = re.search(r"(\w+)$", last)
        tok = m.group(1) if m else ""
        symbol = len(tok) == 1 and (re.search(rf"\b{tok}\b.*\b{tok}$", last) or re.search(rf"\b(?:là|số) {tok}$", last))
        if last[:1] in "-=" and VIET.search(last) and tok.isalpha() and tok.islower() and not VOWEL.search(tok) \
                and not symbol and not re.search(r"\bv v$", last):   # "theo x", "viết tắt là p", "v v" stay
            lines = lines[:-1]
        if k in self.damaged:
            out, skip = [], False
            for line in lines:
                v = _vi(line)
                if line.startswith("- "):
                    skip = False
                elif not line.startswith("="):
                    skip = False
                if skip:
                    continue
                if v is None:
                    out.append(line)
                    continue
                fixed, margin = self.repair(v)
                if margin < MARGIN:
                    skip = line.startswith("- ")      # a dropped meaning takes its examples with it
                    continue
                out.append(line[: len(line) - len(v)] + fixed)
            lines = out
        if lines == main.rstrip("\n").split("\n"):
            return text
        return "\n".join(lines) + ("\n" + sep + rest if sep else "")
