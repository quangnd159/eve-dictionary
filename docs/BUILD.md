# How EVE is built

This document explains every stage of the pipeline: what each source contributes, the rules that decide whether a piece of data gets into the dictionary, and how accurate the result has been measured to be. The guiding rule is **when in doubt, leave it out**. A missing example or collocation costs the learner little. A wrong one teaches them something false.

For the data format see [SCHEMA.md](SCHEMA.md). For build commands see the README's *Rebuild* section.

```
sources/                    parse_*.py                 build/intermediate/        merge.py + enrich_*.py      dataset/
 kaikki-en (Wiktionary) ──▶ parse_wiktionary_en.py ──▶ wiktionary_en.jsonl.gz ─┐
 kaikki-vi (vi.wikt)    ──▶ parse_wiktionary_vi.py ──▶ wiktionary_vi.jsonl.gz ─┤
 fvdp (OVDP Anh-Việt)   ──▶ parse_fvdp.py          ──▶ fvdp.jsonl.gz          ─┤   merge.py ──▶ eve.jsonl.gz
 cefr (CEFR-J, Octanove)──▶ parse_cefr.py          ──▶ cefr.jsonl.gz          ─┼─▶  ├ enrich_cleanup         eve.sqlite
 tatoeba                ──▶ parse_tatoeba.py       ──▶ tatoeba.jsonl.gz       ─┤    ├ enrich_examples            │
 oewn (WordNet 2025)    ──▶ parse_oewn.py          ──▶ oewn.jsonl.gz          ─┤    ├ enrich_ipa (+cmudict)      │
 corpus (FineWiki,      ──▶ colloc_extract.py      ──▶ build/colloc/*.pkl          ├ enrich_family              ▼
         FineWeb-Edu)        colloc_score.py       ──▶ collocations.jsonl.gz  ─┘    └ enrich_collocations   export_stardict.py
                                                                                                          + render.py
```

## 1. Core merge (`merge.py`)

- **English** comes from Wiktionary (via Wiktextract): senses, usage labels, examples, IPA, inflections, synonyms, etymology, and the translation tables that give per-sense Vietnamese.
- **Vietnamese** comes from FVDP/OVDP: meanings by part of speech, bilingual examples, idioms and specialist terms. Vietnamese Wiktionary is used only when FVDP has nothing.
- **CEFR** comes from CEFR-J (A1–B2) and Octanove (C1–C2), by part of speech. **Frequency** comes from wordfreq.
- Merging rules:
  - **Homographs:** FVDP groups are attached to the Wiktionary etymology whose senses they match (*bank* money → "ngân hàng", *bank* river → "bờ").
  - **Translation tables:** each table is aligned to the English sense with the most similar gloss. Tables that can't be aligned go into `vi_other` and aren't guessed.
  - **Tiers:** every entry gets a tier from 1 to 4 (rules in the README), which decides which build it appears in.

## 2. Clean-up (`enrich_cleanup.py`)

Wiktionary data contains artefacts that read as errors to a learner.

| Problem | Rule |
|---|---|
| Lines like "See also …", quotations and citations stored as examples | removed |
| Lines that only restate the inflection ("số nhiều của cat", "quá khứ và phân từ quá khứ của leave") under an inflected form | removed (the "plural of cat" line already says it) |
| *news* labelled "plural of new" | a plural label is dropped when every noun sense (at least two) is uncountable |
| Coined comparatives listed first (*disgustinger*, *stronglier*) | *more/most …* is shown unless the one-word form is actually used (Zipf ≥ 1); nonstandard forms (*badder*) never win |
| Synonym lists polluted by rare, dialectal or self-referential words (*posken*, the headword itself) | **Wiktionary proposes, WordNet confirms.** A block-level synonym must share a synset or adjective cluster with the word in Open English WordNet. A sense-level synonym must be WordNet-confirmed, or be a tier-1 word with the same part of speech. Antonyms are kept as they are. |
| "Derived terms" lists with hundreds of obscure compounds | only derived terms that are tier ≤ 2 entries are kept |

## 3. Bilingual example sentences: Tatoeba (`parse_tatoeba.py`, `enrich_examples.py`)

**Which pairs are accepted.** A pair is kept only if all of these hold:
- the Vietnamese sentence was written by a self-declared native speaker;
- the English sentence was written by a native or near-native speaker (skill level 4 or higher);
- neither sentence carries a maintenance tag (`@needs native check`, `@change`…) or a content warning;
- the English sentence is 3–20 words long.

Of all EN–VI pairs, **13,766** pass.

**Attaching a sentence to a headword.** Each English sentence is parsed with spaCy's transformer model. A sentence is attached to a headword's part-of-speech block only when all of these agree:

1. spaCy's lemma and POS (*saw* → *see*, verb).
2. EVE's own inflection table (*saw* is a listed form of *see*).
3. The entry has a block for that POS.
4. **Phrasal verbs:** *"The plane took off"* goes to *take off*, never to *take*.
5. **Homographs** with several same-POS blocks: the Vietnamese sentence must share syllables with exactly one block's Vietnamese meanings, or one block must clearly dominate. Otherwise the sentence is skipped.
6. **Capitalised words:** a capitalised word in mid-sentence is matched only to a capitalised headword (*Hungarian*, not *hungarian*).
7. **Hyphens:** words that are part of a hyphenated compound (*Wi-Fi*) aren't matched.
8. **Content:** sentences with explicit content are skipped.

Ranking prefers proofread (OK-tagged), mid-length sentences without proper names. Each block gets at most 3.

**Result:** 37,236 attachments across 4,715 blocks in 4,305 entries. 1,089 candidate matches were rejected by the checks above.

**Measured accuracy:** a hand audit of 60 random attachments found 60 correct. About 5% of Vietnamese sentences have small typos that exist in Tatoeba itself.

## 4. Pronunciation gaps: CMUdict (`cmudict_ipa.py`, `enrich_ipa.py`)

Wiktionary has no IPA for many inflected and derived words (*smiled*, *additionally*). CMUdict covers them, but about 2% of its entries are wrong.

**How it's used.** A CMUdict pronunciation is converted to Wiktionary-style US IPA: stress before the syllable onset, maximal-onset syllabification, and no mark on monosyllables. It is accepted only when a related word's Wiktionary IPA confirms it:

- **Inflections** (*smiled* ← *smile*): the consonant skeleton must equal the lemma's plus an inflectional ending, with at most one extra syllable.
- **Derived words** (*sadness* ← *sad*): the skeleton must start with the base's skeleton, with at most three extra syllables.

Proper names and unconfirmed words get no IPA.

**Result:** 7,686 inflected and 1,168 derived words filled. 4,349 were left blank because they couldn't be confirmed. These entries are marked `"src": "cmudict"`.

## 5. Word families: Open English WordNet 2025 (`parse_oewn.py`, `enrich_family.py`)

*decide → decision, decisive, decisively*

**Rules:**
- Links come only from WordNet's curated `derivation` and `pertainym` relations, at most two hops away.
- Members must share the headword's stem. WordNet also links by meaning (*child → puerile*, *light → photic*), and those links are dropped.
- Members must be tier ≤ 2 entries with Zipf ≥ 2.5.
- Inflections (*deciding*) and case variants (*Republican*) are excluded.
- At most 8 members.

**Result:** 16,426 entries have a family.

## 6. Collocations (`colloc_extract.py`, `colloc_score.py`, `enrich_collocations.py`)

*make a decision, heavy rain, depend on, highly unlikely*

**Extraction.** Two independent corpora are parsed with spaCy's transformer model:
- **FineWiki:** English Wikipedia, clean encyclopedic prose.
- **FineWeb-Edu:** educational web pages, more everyday and instructional language.

Only prose paragraphs are used. Headings, lists, tables and number-heavy text are skipped. Grammatical pairs are counted by dependency relation, not by word adjacency:

| Pattern | Example |
|---|---|
| verb + object (including passives: "a decision was made") | make + decision |
| adjective + noun | heavy + rain |
| noun + noun | traffic + jam |
| subject + verb | rain + fall |
| adverb + adjective | highly + unlikely |
| verb + -ly adverb | speak + fluently |
| verb/adjective/noun + preposition (with an object) | depend + on, interested + in, reason + for |

Named entities, numbers and proper nouns are excluded. Guards found during hand evaluation of the pilot:

| Guard | Without it |
|---|---|
| Tokens inside hyphenated compounds are skipped | *decision* + *making* (decision-making), *east* + *west* |
| Phrasal verbs keep their particle | *carry* + *study* (it is *carry out* a study) |
| Adjectives modifying a multi-word compound and nouns inside longer compounds are skipped | *basic* + *block* (basic building block), *grade* + *point* (grade point average) |
| A preposition counts only when its object is an ordinary noun or pronoun | *make* + *in* ("made in 1990"), *play* + *in* ("played in London") |
| The surface form is tracked per pair; if ≥ 90% of uses share one inflected form, that form is shown | *specie* (species), *young brother* (younger brother), *liberal art* (liberal arts) |

**Scoring.** A pair is kept only if all of these hold:
1. It occurs **in both corpora**, at least 3 times each, in at least 3 different documents each. This removes artefacts of one corpus or one document.
2. Its pooled **logDice** (Rychlý 2008, the measure Sketch Engine uses) is at least 6. Weakly associated pairs are dropped.
3. Its **lift** (observed count ÷ count expected by chance within the pattern) is at least 2.5. Prepositions need 3, subject + verb needs 8, and *have* + noun needs 6. This drops pairs that are just two frequent words meeting: *very important* (lift 1.2), *make usually* (1.8), *role of* (0.9).
4. **For prepositions:**
   - the preposition accounts for at least 15% of the head word's prepositional uses;
   - the head word is followed by it in at least 6% of all its occurrences, or 3% if lift ≥ 6.

   This separates dependent prepositions (*role in* 13%, *effect on* 15%, *similar to* 28%, *attention to* 3.5% with lift 6.5) from free modifiers (*women with* 3%, *plants in* 4%).
5. Excluded words:
   - determiner-like adjectives before nouns (*other, such, same, own, enough…*);
   - vague nouns (*thing, way, lot…*);
   - grammatical and sentence adverbs (*very, more, so, usually, finally…*), which combine with almost anything.
6. **At merge:**
   - both words must be tier ≤ 2 EVE entries with the part of speech the pattern requires;
   - a pair whose headword appears in one inflected form is shown as the whole phrase (*younger brother*), and only if that form belongs to a single lemma (*better for* could be *good* or *well*, so it isn't shown);
   - pairs stored under a lemmatiser slip move to the real word (*specie* → *species*).

Collocates are ranked by logDice. The full build shows 6 per pattern, the lite build 4. Example sentences come from Wikipedia. They are 6–22 tokens long, contain no names, entities, numbers or brackets, start with a common English word, and have few rare words.

**Result:** from 41.0M tokens of FineWiki and 40.5M of FineWeb-Edu, 42,060 pairs pass scoring, and 44,926 collocation items are shown on 8,043 entries.

**Measured accuracy:** a random sample of displayed collocations is evaluated by hand before each release, and rules are tightened after every error. For this release, 300 random items gave 292 correct, 7 weak (true but not worth teaching) and 1 wrong. That is **99.7%** precision, or 97.3% counting weak items as errors. Every verdict, and the earlier audits, are in [collocation-audit.md](collocation-audit.md).

## 7. Export (`render.py`, `export_stardict.py`, `stardict.py`, `verify_stardict.py`)

Both builds are rendered from the same dataset using two profiles.

- **`RICH`** (GoldenDict, KOReader):
  - typeset HTML with inline styles only, so it never affects other dictionaries shown on the same page;
  - clickable cross-references;
  - dictzip compression;
  - a `.syn` file for inflected forms.
- **`LEAN`** (CrossInk / Xteink):
  - uses only markup the CrossInk renderer supports: bold, italic, underline, blockquote and lists;
  - uncompressed `.dict`;
  - inflected forms as index aliases;
  - pre-built `.oft`/`.cspt` lookup files.
  - **Inflected forms open the lemma.** CrossInk can't follow links, so a stub saying "plural of cat" would be a dead end.
    - A form that is only an inflection of one word (*cats, went, children, kept*) opens the lemma's full article under a "→ cat" line. It must be a single lemma by an inflection tag, not a spelling variant, with no English sense of its own beyond obsolete or rare ones, and with everything FVDP lists under it repeated on the lemma: at least 80% of its Vietnamese meanings and all of its idioms and specialist terms. The "→ cat" line is stored just before the lemma's article: the lemma's index row skips it and the form's row includes it, so this costs no space.
    - A form with meanings of its own (*taken* "in a relationship", *disgusting*, *dogs* "feet") shows its own senses, minus anything the lemma already has, then "→ take" and the lemma's full article.
    - Forms of two different words (*leaves*: leaf, leave) keep a short card for each.

`verify_stardict.py` reads each build back the way a client would: sort order, counts, synonym ordinals and dictzip chunks. Every lite article is also checked to parse as XML, because CrossInk falls back to plain text on malformed HTML.

## Reproducing

```bash
make                       # downloads sources on first run, then parse → merge → export → verify → zip
make collocations                        # this release: shard 000_00000 of each corpus, 35M words each (~5 h on an M-series GPU)
make collocations WIKI_SHARDS="000_00000 000_00001" COLLOC_WORDS=50000000   # more data
```

Corpus parsing is the only slow step: about 5k tokens/s on an Apple-silicon GPU. Everything else runs in a few minutes. Exact source URLs and retrieval dates are in `sources/SOURCES.json` and in the dataset's `_meta` line.
