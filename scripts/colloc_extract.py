"""Count grammatical word pairs (collocation candidates) in a parquet corpus shard.

    python scripts/colloc_extract.py CORPUS_NAME SHARD.parquet MAX_WORDS [--examples]

Relations (spaCy transformer parse; lemmas; named entities, numbers and proper nouns excluded):
  V_OBJ   verb + object noun          make + decision   (incl. passive subjects: "a decision was made")
  ADJ_N   adjective + noun            heavy + rain
  N_N     noun modifier + noun        traffic + jam
  ADV_ADJ adverb + adjective          highly + unlikely
  V_ADV   verb + -ly adverb           speak + fluently
  N_V     subject noun + verb         rain + fall
  V_PREP  verb + preposition (+obj)   depend + on
  ADJ_PREP adjective + preposition    interested + in
  N_PREP  noun + preposition          reason + for
Guards: tokens inside hyphenated compounds are skipped ("decision-making" is not decision + making); noun
modifiers keep their surface form ("media attention", not lemma "medium"); a preposition counts only when its
object is an ordinary noun or pronoun, not a date, place, name or number ("made in 1990" is not make + in);
phrasal verbs keep their particle ("carried out a study" is carry out + study); an adjective modifying a
multi-word compound is skipped ("basic building block" is not basic + block), as are nouns inside longer
compounds ("grade point average"). For noun/adjective/adverb slots the extractor also counts how often the
surface form differs from the lemma, so the scorer can show "native species", "younger brother" and
"significantly higher" instead of the lemmatiser's "specie", "young brother", "significantly high".
Output: build/colloc/<corpus>-<shard>.pkl with {key: [count, n_docs]}, marginals, and (with --examples)
the best short example sentence per pair, with character spans of both words for bolding.
"""
from __future__ import annotations

import pickle
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq
from wordfreq import zipf_frequency

from common import BUILD

OUT = BUILD / "colloc"
OUT.mkdir(parents=True, exist_ok=True)
PREPS = set("about above across after against along among around at before behind below beneath beside between beyond "
            "by despite during for from in inside into like near of off on onto out outside over past since through "
            "throughout to toward towards under underneath until upon with within without".split())
SKIP_VERBS = {"be"}
WORD = re.compile(r"^[a-z][a-z'-]*[a-z]$")


def paragraphs(path: str, max_words: int):
    pf = pq.ParquetFile(path)
    words = 0
    doc = 0
    for batch in pf.iter_batches(columns=["text"], batch_size=256):
        for text in batch.column(0).to_pylist():
            doc += 1
            for para in (text or "").split("\n"):
                para = para.strip()
                # prose only: skip headings, lists, tables, short lines and digit-heavy text
                if len(para) < 80 or para[0] in "#|*-=>[{" or not para[-1] in ".!?\"'”)":
                    continue
                if sum(c.isdigit() for c in para) > len(para) * 0.05:
                    continue
                n = para.count(" ") + 1
                words += n
                yield doc, para
                if words >= max_words:
                    return


def ok_tok(t) -> bool:
    return not t.ent_type_ and t.pos_ in ("NOUN", "VERB", "ADJ", "ADV", "ADP") and bool(WORD.match(t.lemma_.lower()))


def hyphenated(t) -> bool:
    doc = t.doc
    return (t.i > 0 and doc[t.i - 1].text in "-‐–") or (t.i + 1 < len(doc) and doc[t.i + 1].text in "-‐–")


def plain_obj(t) -> bool:
    objs = [c for c in t.children if c.dep_ == "pobj"]
    return bool(objs) and all(not o.ent_type_ and not o.like_num and o.pos_ in ("NOUN", "PRON") for o in objs)


def lem(t) -> str:
    base = t.lemma_.lower()
    if t.pos_ == "VERB":
        prt = [c.lower_ for c in t.children if c.dep_ == "prt"]
        if prt:
            return f"{base} {prt[0]}"
    return base


def in_long_compound(t) -> bool:
    return t.dep_ == "compound" or any(c.dep_ == "compound" for c in t.children)


def pairs(sent):
    for t in sent:
        if not ok_tok(t) or hyphenated(t):
            continue
        h = t.head
        if h is t or not ok_tok(h) or hyphenated(h):
            continue
        d, hl, tl = t.dep_, lem(h), lem(t)
        if d in ("dobj", "nsubjpass") and t.pos_ == "NOUN" and h.pos_ == "VERB" and hl not in SKIP_VERBS:
            yield "V_OBJ", hl, tl, h, t
        elif d == "nsubj" and t.pos_ == "NOUN" and h.pos_ == "VERB" and hl not in SKIP_VERBS:
            yield "N_V", tl, hl, t, h
        elif d == "amod" and t.pos_ == "ADJ" and h.pos_ == "NOUN" and not any(c.dep_ == "compound" for c in h.children):
            yield "ADJ_N", tl, hl, t, h
        elif (d == "compound" and t.pos_ == "NOUN" and h.pos_ == "NOUN" and WORD.match(t.lower_)
              and not in_long_compound(h) and not any(c.dep_ == "compound" for c in t.children)):
            yield "N_N", t.lower_, hl, t, h
        elif d == "advmod" and t.pos_ == "ADV" and h.pos_ == "ADJ":
            yield "ADV_ADJ", tl, hl, t, h
        elif d == "advmod" and t.pos_ == "ADV" and h.pos_ == "VERB" and tl.endswith("ly"):
            yield "V_ADV", hl, tl, h, t
        elif d == "prep" and t.pos_ == "ADP" and tl in PREPS and plain_obj(t):
            rel = {"VERB": "V_PREP", "ADJ": "ADJ_PREP", "NOUN": "N_PREP"}.get(h.pos_)
            if rel and hl not in SKIP_VERBS:
                yield rel, hl, tl, h, t


def example_score(sent) -> float | None:
    """Learner-friendly example: 6–22 tokens, no names/entities/numbers, starts with a common English word."""
    n = len(sent)
    if not 6 <= n <= 22:
        return None
    if any(t.ent_type_ or t.pos_ == "PROPN" or t.like_num for t in sent):
        return None
    txt = sent.text
    if not txt[:1].isupper() or txt[-1] not in ".!?" or any(c in txt for c in "()[]{};:/\"“”"):
        return None
    if any(t.text[:1].isupper() and t.text != "I" for t in sent[1:]):
        return None
    if zipf_frequency(sent[0].lower_, "en") < 3.5:
        return None
    rare = sum(1 for t in sent if t.is_alpha and zipf_frequency(t.lower_, "en") < 2.5)
    return abs(n - 12) + 3 * rare


def main():
    corpus, path, max_words = sys.argv[1], sys.argv[2], int(sys.argv[3])
    want_examples = "--examples" in sys.argv
    import spacy
    spacy.prefer_gpu()
    nlp = spacy.load("en_core_web_trf")
    # count, n_docs, last doc, n inflected (slot a, slot b), an inflected surface form (slot a, slot b)
    counts: dict = defaultdict(lambda: [0, 0, -1, 0, 0, "", ""])
    marg = Counter()  # (rel, slot, lemma) marginals
    examples: dict = {}
    t0, nw, last = time.time(), 0, 0
    stream = paragraphs(path, max_words)
    docs_of = []

    def texts():
        for doc_id, para in stream:
            docs_of.append(doc_id)
            yield para

    out = OUT / f"{corpus}-{Path(path).stem}.pkl"

    def save():
        tmp = out.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump({"corpus": corpus, "tokens": nw, "counts": {k: v[:2] + v[3:] for k, v in counts.items()},
                         "marg": dict(marg), "examples": {k: [c[1:] for c in v] for k, v in examples.items()}}, f)
        tmp.replace(out)

    next_save = 5_000_000
    for i, doc in enumerate(nlp.pipe(texts(), batch_size=64)):
        doc_id = docs_of[i]
        nw += len(doc)
        for sent in doc.sents:
            ex_score = example_score(sent) if want_examples else None
            for rel, a, b, ta, tb in pairs(sent):
                key = (rel, a, b)
                c = counts[key]
                c[0] += 1
                if c[2] != doc_id:
                    c[1] += 1
                    c[2] = doc_id
                for slot, tok, lemma in ((0, ta, a), (1, tb, b)):
                    if tok.pos_ in ("NOUN", "ADJ", "ADV") and tok.lower_ != lemma:
                        c[3 + slot] += 1
                        c[5 + slot] = tok.lower_
                marg[(rel, 0, a)] += 1
                marg[(rel, 1, b)] += 1
                if ex_score is not None:
                    cands = examples.setdefault(key, [])
                    if len(cands) < 3 or ex_score < cands[-1][0]:
                        off = sent.start_char
                        spans = sorted([[ta.idx - off, ta.idx - off + len(ta)], [tb.idx - off, tb.idx - off + len(tb)]])
                        if all(c[1] != sent.text for c in cands):
                            cands.append((ex_score, sent.text, spans))
                            cands.sort(key=lambda c: c[0])
                            del cands[3:]
        if nw - last >= 250_000:
            last = nw
            rate = nw / (time.time() - t0)
            print(f"  {corpus}: {nw:,} tokens, {len(counts):,} pairs, {rate:,.0f} tok/s", file=sys.stderr, flush=True)
        if nw >= next_save:  # checkpoint, so partial results can be scored while a long run continues
            save()
            next_save += 5_000_000
    save()
    print(f"{corpus}: {nw:,} tokens -> {len(counts):,} pairs, {len(examples):,} examples -> {out} "
          f"({time.time() - t0:,.0f}s)", file=sys.stderr)


if __name__ == "__main__":
    main()
