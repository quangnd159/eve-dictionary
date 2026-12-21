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
         FineWeb-Edu)        colloc_score.py       ──▶ collocations.jsonl.gz  ─┤    ├ enrich_collocations   export_stardict.py
                             phrase_counts.py      ──▶ phrase_counts.json     ─┤    └ enrich_ai             + render.py
 ai/learner*.jsonl      ◀── ai_learner.py, ai_review.py (Claude; reads pre_ai.sqlite) ─┘                    export_reverse.py
```

## 1. Core merge (`merge.py`)

- **English** comes from Wiktionary (via Wiktextract): senses, usage labels, examples, IPA, inflections, synonyms, etymology, and the translation tables that give per-sense Vietnamese.
- **Vietnamese** comes from FVDP/OVDP: meanings by part of speech, bilingual examples and idioms. Its specialist glossaries are not used (see below). Vietnamese Wiktionary is used only when FVDP has nothing.
- **CEFR** comes from CEFR-J (A1–B2) and Octanove (C1–C2), by part of speech. **Frequency** comes from wordfreq.
- Merging rules:
  - **Homographs:** an FVDP group is attached to a Wiktionary etymology only when that etymology's own translations confirm it (*bank* money → "ngân hàng", *bank* river → "bờ"), or when it is the only block of that part of speech. Otherwise the pairing would be a guess: attaching to the first etymology put *retort* "bình cổ cong" (a flask) under "a witty reply", and attaching to the one with most current senses put *bun* "chú thỏ" under "a marijuana cigarette". Such groups stand on their own, ahead of the etymologies, with no English beside them. Pairing by elimination (two FVDP noun groups, two noun etymologies, one pair confirmed, so the other is forced) was tested and is not used: in a sample of 19 of its 145 pairings, about half were wrong (*wear* "mòn đi" on "to guard", *abate* "dịu đi" on "to seize land"), because FVDP does not split a word's meanings the way Wiktionary splits etymologies. FVDP is never paired with a block that is only Internet usage, which it predates (*sus* "phát hiện ra" ≠ "to suspend an account").
  - **Translation tables:** each table is aligned to the English sense with the most similar gloss. Tables that can't be aligned go into `vi_other` and aren't guessed. A table that the dump hangs on a sub-sense but whose heading names the parent sense is moved to the parent (*big*: "of a great size" → lớn, to, bự belongs to "Of great size, large.", not to "Fat."). Five misspelt translations that sit next to their correct form are removed (*hinder*: "cả trở" beside "cản trở"; *West*: "phưng tây"); the other 88 near-identical pairs are real variants (căn tin/căng tin, ăngten/ăng-ten).
  - **Heteronyms:** when a word's Wiktionary blocks are pronounced differently (beyond stress, length, optional-r and diacritic notation), each block keeps its own pronunciation and shows it in its heading, instead of one for the whole entry: *lead* /lɛd/ (the metal) and /ˈliːd/ (to lead), *present*, *close*, *use*, *record*. 918 entries.
  - **Tiers:** every entry gets a tier from 1 to 4 (rules in the README), which decides which build it appears in.
  - **FVDP's lowercase names:** FVDP lowercases headwords, so "tháng mười hai" sat on a separate *december* entry and the CEFR word *December* had no Vietnamese. FVDP's article (and Vietnamese Wiktionary's copy of it) moves to the capitalised spelling when English Wiktionary has no lowercase entry or form of it, only one capitalised spelling exists, and either the word is on a CEFR list (23 words: months, weekdays, *CV*, *DJ*, *HIV*, *Olympic*…) or the corpora show the lowercase spelling is barely used: at most 5% of 20 or more mid-sentence uses (*burmese* → *Burmese*, *cpu* → *CPU*; 579 articles). In that second case every FVDP part of speech must be one the capitalised word has in Wiktionary, because some lowercase words are real nouns named after a place: *paraguay* ("chè matê") stays off *Paraguay*, the country. A word Wiktionary also has in lowercase stays where it is (*june* is also a verb, *ax* a spelling of *axe*), since FVDP may mean that word.
  - **FVDP articles holding another word:** *india* holds *Indian*'s article (/'indjən/, "người Ân-ddộ; người da đỏ"), *malawi* "người Malauy" (a Malawian), *jordan* only a fragment ("ùi màng để đi đái đêm)"). The text is clean, so nothing detects them; they were found by checking every lowercase FVDP article whose capitalised twin is a country, and are not used. A wider search, for articles whose pronunciation matches a neighbouring headword, found almost only intact meanings under a damaged pronunciation, so it is not used as a rule.
  - **Case variants:** *love*, *Love* and *LoVe* are separate entries, but wordfreq ignores case, so all three got love's frequency, and with it tier 1 and the enrichment that tier allows. In each group one main variant keeps the frequency (`case_variants` lists the others in order); the others get `variant_of`, no frequency band and a tier from their own content (*LoVe*, a fandom pairing, had been a core word). The main variant is chosen by, in order: a CEFR listing; having content beyond surname, given-name and place senses (*Sawyer* is only a surname, so *sawyer* leads); how often each spelling is used mid-sentence in the two corpora, where nothing forces a capital (`case_counts.py`: *Japan* 53,576, *japan* 70; *may* 482,897, *May* 93,859), when the group has 20 or more uses; having Vietnamese meanings, on the part of speech or on a sense; the number of senses and meanings; lowercase. An acronym's Vietnamese doesn't lift it above a richer lowercase word, since they are different words (*ARTS*, an airbag system). The StarDict builds show each group as one article, main variant first, because readers list case-insensitive matches in index order, where *LoVe* sorts before *love*.
  - **Frequency of symbols and affixes:** wordfreq strips what it does not count as a letter, so *A+*, */a*, *the-* and *-like* were given the frequency of *a*, *the* and *like* (*the-* was the most common word in the dictionary). When wordfreq reads a headword as a single different token, the headword gets no frequency: 2,141 entries.
  - **Frequency of phrases** (`phrase_counts.py`, `phrase_frequency`): wordfreq has no counts for phrases, so a phrase used to get the frequency of its rarest word, which put *give up*, *look after* and *set up* in the extended tier with no Vietnamese. Each phrase is now counted with its inflected forms (*gave up*, *giving up*), case-insensitively, as contiguous words in the two corpora, and put on wordfreq's scale by the offset measured on a sample of single words counted the same way: *in order to* 5.41, *give up* 4.51, *look after* 3.99. Separated uses (*give it up*) aren't counted, so the figures are a floor; literal uses are (*go to* in "go to school"), which is what a learner meets. Phrases made only of function words with an article or possessive (*to the*, *of his*) keep no count, since Wiktionary lists them for a rare sense the count says nothing about. 114,221 phrases have a corpus frequency; a phrase is core at 3.5 and common at 2.5.
  - **Frequency borrowed from a missing spelling** (`borrowed_frequency`): a word alone in its case group can still carry another spelling's frequency when EVE lacks that spelling. *nyc* (texting for "nice") had *NYC*'s 4.05 and was a core word; *laval* and *tattersall* had their places' and surnames'. When the corpora show a spelling is at most 5% of 20 or more mid-sentence uses, wordfreq's figure is scaled to its share (*cad*: 41 of 1,603 uses, 3.41 → 1.82), or dropped when it has none. CEFR words keep theirs.
- **FVDP clean-up** (`parse_fvdp.py`, `clean_fvdp` in `merge.py`). FVDP's economics and IT glossaries went through a Vietnamese input method at some point, which mangled some of their English. A headword only FVDP has is checked before it is kept:

  | Problem | Rule |
  |---|---|
  | Accented headwords carry another word's article. An accent-adding find-and-replace in the source overwrote headwords: *début* holds "dextrous" ("khéo tay"), *château* holds "chaw-bacon" ("người thô kệch"), *séance* holds "sexy". | FVDP entries with any non-ASCII headword are not used, nor is Vietnamese Wiktionary's Vietnamese for those headwords, since it imported the same articles. Their ASCII twins (*debut*, *chateau*, *seance*) are intact, and Wiktionary still covers *café*, *début*… in English. |
  | Mangled glossary headwords: *Threshold analysí*, *Faradaýs law*, *data definition language (ĐL)*, *Miller - Tydings Act of Đạo luật…* | removed by the same rule |
  | Glossary headwords like *access rate = access speed* | dropped |
  | Capitalised glossary copies of common words (*Concentration*: "(Econ) Sự tập trung.") that hijack a lookup of a capitalised word | dropped when every meaning is an (Econ)/(Tech) line; otherwise folded into the lowercase entry |
  | Meanings that are only a label or dates (*Keynes*: "(Econ) (1883-1946)") or only the word's forms (*undraw*: "(undrew, undrawn)", *oz*: "<snh> oz, ozs") | removed |
  | A noun section under a verb or adjective heading (*lowness*, tính từ: "sự thấp bé…"; *clip*, ngoại động từ: "sự xén, mớ lông xén ra…") | relabelled as a noun when at least ¾ of its meanings are Vietnamese noun phrases (sự, cái, tính, cuộc…; not "(thuộc) sự…", which is how adjectives are glossed) |
  | "(số nhiều)" on a verb or adjective meaning (*arterialise*: "(số nhiều) biến máu tĩnh mạch…", *commensal*: "(số nhiều) hội sinh"): a mis-expanded biology label | the label is removed; on nouns it is kept (*ability*: "(số nhiều) tài năng") |
  | FVDP pronunciations: in a sample of common words about one in five was another word's (*incompliant* "/ˌinkəmˈplaiəbl/", *pathologic* "/ˌpæθəˈlɔdʤikəl/"), lost symbols in the source font (*unwitting* "/nˈwiti/") or used an outdated style (*enfold* "/inˈfould/") | not used. Vietnamese Wiktionary IPA is the only fallback, and only when it is IPA (not a respelling like "bĭl'yən") and not FVDP's transcription copied over |
  | Specialist glossaries (chuyên ngành: kinh tế, kỹ thuật, y học…). On general words they are unordered lists tied to no meaning, often repeating the main meanings and sometimes wrong (*artificial*: "thụ tinh nhân tạo", which is artificial insemination; *bank*: "băng nhóm", a gang). As entries of their own (255k terms), they were checked word by word: an English word's general Vietnamese should appear in the term's translation. A hand check of 40 terms per band found about 92% right where every word checks out, 87% where some do, 65% where none do, and 80% for terms built from words the dictionary lacks (mostly medical Latin): about one in eight wrong or doubtful overall (*on-floor transactions*: "sở giao dịch", the exchange itself; *central error*: "sự phun trào trung tâm"; *dusk effect*: "chu kỳ nén lạnh"; garbled "khoang giun sườn") | not used. Forms whose only FVDP content was a glossary line (*stickers*: "người dân quảng cáo") now open their lemma like any other inflection |
  | Lost letters in two stretches of the source (`fvdp_repair.py`). In the older-format articles from *unquailing* to *uxoriousness* and from *web-winged* to *wizardry* (1,433 articles, mostly common words: *up*, *use*, *usual*, *white*, *which*, *with*, *wide*), every "ả" and "ơ" was deleted and every "ã" became a space: *unscented* "không có hưng thm" (hương thơm), *wide* "rộng r i" (rộng rãi), *which* "h y thử bất cứ phưng pháp nào" (hãy thử… phương pháp…). No other letter is affected, and the newer-format articles in the same stretches are intact | each Vietnamese line is restored with a syllable bigram model of the rest of FVDP: a syllable may take back one "ả" or "ơ", and a space may be a lost "ã". A line is kept only when its best reading beats every other reading by a clear margin; a dropped meaning takes its examples with it. Tested by damaging 4,000 clean FVDP lines the same way: 86% of damaged lines restored, 0.10% of kept lines wrong (mostly transliterated names such as "Asen"). In the real stretches, 3,750 of 3,911 lines are kept (647 repaired) and 161 dropped |
  | Articles cut off mid-syllable: *gamekeeper* "…săn trộm th", *lawn-mower* "máy xén c", *glamorous* "đẹp quyến r" (about 330) | the cut line is dropped (a final letter that is a symbol stays: "theo x", "viết tắt là p") |
  | Vietnamese lines wrapped onto a second line (45): the parser dropped the rest (*which*: "anh ta ở lại đây sáu" / "tháng, trong thời gian đó…") or read it as a meaning of its own (*unsettled*: "(người)") | joined back, without a space when the break split a syllable (*analogize*: "phép lo" / "ại suy"); a line that starts a new meaning without its "- " gets one (*pricker*, *prickly*) |
  | Pieces of a wrapped pronunciation header read as meanings (*first-footer*: "footer) /'fə:st,futə/", *estimate*: "'estimeit/") | removed |
  | A pronunciation glued onto a meaning (77). Usually the next part of speech's stress (*digest*: "tập san thời sự[di'dʤest]") | the pronunciation is removed |
  | …but after gibberish it is the lost header of the next word, whose meanings follow under the wrong headword: *arse* "nhuôi át['ɑ:sinl]" then arsenal's "kho chứa vũ khí đạn dược"; *scholar* "ghuôi ỉ['skɔləli]" then scholarly's "học rộng, uyên thâm" (10 articles: also *brat*, *grandma*, *story-teller*, *understrapper*) | the article ends before the gibberish |
  | Idiom headings with Vietnamese in them: keyboard mojibake ("to go bút", "to hảden the neck", "to dig fỏ") or a meaning filed as an idiom ("ngừng (làm việc)" under *lay*) | a bracketed label is removed ("the man in (mỹ: on) the street", "to sign up (Mỹ)"); an idiom with Vietnamese left is dropped |
  | An empty cross-reference idiom glued onto the next one: "to lay away" followed by "to lay aside to lay before" (to lay away = to lay aside; then *to lay before*) | split back (*lay*, *laid*, *play*, *roll*) |
  | English typos in idioms and example sentences, about 2% of each: "to lock the stablw door after the horse has been stolen", "sauce for the goose is suace for the gander", "the reek of tobaco", "to stanf near the fire" | an idiom or example goes when one of its words is unknown to both wordfreq and English Wiktionary (which still knows the rare real ones: *kailyard*, *dimissory*, *jugful*). Unbalanced brackets are removed ("to save one's neck]") |
  | Example lines with " : " instead of "+" between English and Vietnamese (*hometown*: "My hometown has a beautiful beach : Quê tôi có bãi biển đẹp"), and untranslated fragments ("t to die down" under *die*, "ắ" and "...f" under *jack-priest*) | split at " : " when the right side is Vietnamese; an untranslated example is kept only if it has five or more words (*oblivion*: "Hundreds of homes were bombed into oblivion during the first week of the war") |
  | Field labels written as abbreviations: "<thgt> tiệc ngọt", "<Mỹ><qsự><lóng> …" | expanded to the labels used elsewhere: "(thông tục) tiệc ngọt", "(Mỹ, quân sự, từ lóng) …" |

  Vietnamese Wiktionary also files some non-English words under English: Vietnamese ("chiến tranh", "phở"), other scripts ("πίτσα", "白宮") and copies of FVDP's mojibake ("other thíng equal"). A headword that only Vietnamese Wiktionary has is dropped if it is one of these.

  Vietnamese Wiktionary imported FVDP's articles with their damage, so it is not used as a fallback for a headword whose FVDP article lost letters or carries the next word's article (without this, *arse* would get arsenal's "kho chứa vũ khí đạn dược" back, and *unsurpassed* "không trội hn"). Its meanings that still carry FVDP debris (a glued pronunciation, "[[…]]", a cut-off ending such as "giúp trí nh") are dropped; the rest stays (*mnemonic*: "thuật nhớ: cách nhớ…").

  FVDP files determiners as adjectives (tính từ: *which* "nào", *this* "này", *my* "của tôi"). When Wiktionary has the word as a determiner and not as an adjective, the Vietnamese goes to the determiner (30 common words: another, any, each, every, few, his, its, more, some, such, that, what, your…).

  A Vietnamese Wiktionary meaning whose English example is the English sense's own pairs with that sense, even a web-only one (*this*, interjection: "cho biết sự chấp thuận…" with "― This!"). In the Vietnamese panel, fallback examples without a Vietnamese translation are not shown, since they repeat the English sense.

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

## 7. Learner layer: AI (`ai_learner.py`, `ai_review.py`, `enrich_ai.py`)

Wiktionary's sense lists are exhaustive and follow history, not use, and FVDP's Vietnamese is tied to no English sense and is sometimes garbled. For core words this layer puts what a learner needs first. It is the only content in EVE written by a model. It is labelled AI wherever it shows ("Nghĩa thông dụng" with an AI tag in the full build, "(AI)" in the lite build and in EVE-VA), it is kept in `sources/ai/` apart from source data, and a rebuild reads it from there without calling a model.

**What the model sees and returns.** For each headword, the model sees its English Wiktionary senses by part of speech and etymology (gloss, tags, one short example, the sense's translation-table Vietnamese) and its FVDP and Vietnamese Wiktionary meanings with up to two bilingual examples. `ai_learner.py show WORD` prints exactly this. It returns:
- **The senses a learner needs**, most common first, usually 1–4 per part of speech. Each has:
  - the Wiktionary senses it covers;
  - a new plain-English definition of at most 20 words, not copied from Wiktionary or any published dictionary;
  - grammar codes ([C], [T], [+ to infinitive]…) and a register label;
  - 1–3 Vietnamese equivalents;
  - one example of 6–16 words with a natural Vietnamese translation.
- **A verdict on every FVDP meaning**, one of:
  - the Wiktionary sense it translates;
  - "none": right, but not a sense Wiktionary lists;
  - "wrong": garbled, another word's, or a mistranslation;
  - a sense plus the part of the line that is right, copied exactly ("a2.1 :: tử tế, ân cần, có lòng tốt"). "none :: những năm ba mươi" keeps the right part of a line no sense covers: *thirty*'s FVDP line goes on to describe the forties.

**Checks.** An answer is kept only if it passes all of these:
- the senses it points to exist and have its part of speech;
- each definition has at most 26 words;
- the Vietnamese and the example's translation are Vietnamese;
- each example uses the headword or one of its forms (a clitic may be attached: *'m* in "I'm");
- a kept part of an FVDP line is pieces of that line, copied exactly.

A word that fails is asked again once with the errors, then left out. Answers store the glosses and FVDP text they point to, not ids, so the layer still attaches after the sources are rebuilt. A sense whose gloss has gone is skipped and counted: none in this release.

**Coverage and models.** 8,655 CEFR words were written with Claude Opus, and 13,412 other tier-1 words and phrases with Opus, then Sonnet. Inflections show their lemma's layer, and proper names and symbols have none. *IMO* is left out because its only Wiktionary sense was an unexpanded template ("Template:init of."); such glosses are now dropped by the parser.

**Main meanings that head their subsenses.** Wiktionary sometimes gives a word's main meaning only as the heading of its subsenses. *stepmother* has "A woman who is a subsequent wife or partner of a person's parent…" only as the parent of a figurative sense and an animal sense, so the model, shown only the subsenses, wrote *stepmother* without its main meaning. These headings are now offered as senses of their own, except headers such as "Terms relating to animals." and ones ending in ":". A reference to one resolves to its first subsense, where the full entry shows the heading. 1,085 core words have such a heading and were rewritten.

**Measured quality.** `ai_review.py` asks another model to judge each sense: *ok*, *minor* (understandable, but the wording or a translation could be better) or *wrong* (a learner would be misled).

| Review | Senses | ok | minor | wrong |
|---|---|---|---|---|
| Opus, every CEFR word | 28,975 | 86% | 14% | 65 (0.2%) |
| Codex (OpenAI), 50 random words of the final layer | 114 | 89% | 11% | 0 |

The 63 words with a wrong sense were rewritten with the reviewer's notes. For example, *fast* "ăn chay" (eating vegetarian) became "nhịn ăn", and a gun's *hammer* "cò súng" (the trigger) became "búa (súng)". Answers regenerated after review (`learner-fixes*.jsonl`) replace earlier ones. During development, Codex samples measured 87% ok, 11% minor and 2% wrong; the prompt's fourth revision brought wrong down to 1.5%. Tier-1 words outside CEFR have had only the sample review.

**What `enrich_ai.py` does with it.**
- Attaches the senses as `learner` (see [SCHEMA.md](SCHEMA.md)).
- Moves each FVDP meaning onto the sense it translates (45,479). When the model kept only part of a line, only that part moves (1,894).
- Drops the meanings judged wrong (1,404) and the blocks they leave empty (1,787).
- Leaves FVDP meanings judged "none" where they were.

The dataset before this step is saved as `build/intermediate/pre_ai.sqlite`, which is what `ai_learner.py` reads.

## 8. Export (`render.py`, `export_stardict.py`, `stardict.py`, `verify_stardict.py`)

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
    - A form that is only an inflection of one word (*cats, went, children, kept*) opens the lemma's full article under a "→ cat" line. It must be a single lemma by an inflection tag, not a spelling variant, with no English sense of its own beyond obsolete or rare ones, and with everything FVDP lists under it repeated on the lemma: at least 80% of its Vietnamese meanings and all of its idioms. The "→ cat" line is stored just before the lemma's article: the lemma's index row skips it and the form's row includes it, so this costs no space.
    - A form with meanings of its own (*taken* "in a relationship", *disgusting*, *dogs* "feet") shows its own senses, minus anything the lemma already has, then "→ take" and the lemma's full article.
    - Forms of two different words (*leaves*: leaf, leave) keep a short card for each.
- **`LICORICE`** (Xteink's stock firmware, XTOS Licorice, through the [Dictionary mini app](https://github.com/omer-faruq-xteink/touch-licorice-apps); `export_licorice.py`, `render_plain.py`):
  - The app can't read StarDict itself. Its converter (`stardict2shards.py`) turns each article into one line of plain text, cuts it at 1,500 characters and packs ~200 KB files. The app's folder holds 512 of them. So this build is StarDict written for that converter: `<div>` lines (sametypesequence=h, since the converter unwraps plain-text articles) and an uncompressed `.dict`.
  - **Every article fits 1,500 characters whole.** It is rendered at the first step of a ladder that fits: first the full Wiktionary/FVDP senses lose their examples, then they shrink and go, then the collocations, idioms and case variants, then the learner layer's examples (later senses first). Only ~50 articles (*run*, *get*) need more than the ladder gives; they stop at a whole line with "…".
  - **What goes in:** tiers 1–2, and tier 3 words with Vietnamese meanings or Zipf ≥ 2.0. About 450,000 English-only rarities stay in the other builds.
  - **One row per word.** The app matches without case (*Bank* finds *bank*), so case variants have no rows of their own; they are shown below the main spelling when there is room. EVE-VA keys that differ only in case (*miền Nam*, *miền nam*) are merged.
  - **Inflected forms are short.** *went* is "→ past of go · A1" with go's main meaning in a line or two, not a copy of go's article: 150,000 such entries would not fit otherwise, and the app's suggestions put *go* one tap away. A form with meanings of its own (*taken*) shows them, minus what FVDP copied from the lemma.
  - Each line kind matches what the app indents: "• " for Vietnamese meanings, "→ " for a translation or the lemma, "“" for an example.
  - The names **EVE Anh-Việt** and **EVE Việt-Anh** fit the app's title bar, which cuts at 16 bytes and would split a letter in "EVE - từ điển…".
  - `verify_stardict.py` reads each article back as the converter would and checks the length, the number of files, one row per word, and that *went*, *cats*, *taken*, *bank* and *lead* read as above.
- **Form-of lines** ("plural of cat", "past / past participle of keep") are shown only when the lemma agrees. Wiktionary's form-of data includes etymology, rare readings and parsing slips that are false for a learner (*hinder* "comparative of hind", *saga* "plural of sagum", *lore* "past participle of lose", *ch* "short for radio").
  - **Grammar** (plural, past, -ing form…): the lemma must have the part of speech the relation needs, and its page must link the form. A colloquial or nonstandard link must also appear in the lemma's inflection table: *laid* is not "past participle of lie", and *lain* is not that of *lay*.
  - **When the form has meanings of its own:**
    - The lemma must be a word learners meet (Vietnamese meanings or a CEFR level for that part of speech).
    - The lemma's own page must list the form: *toll* is not "past participle of tell", *backer* is not "comparative of back".
    - The relation must not be obsolete, archaic or rare.
    - An *-er* word must not be an incidental comparative. It is not shown if CEFR lists the *-er* word itself only as a noun or verb, or if the adjective is uncommon (Zipf < 4.5) and the *-er* word is more common by at least 0.3 Zipf (*number*, *hinder*).
    - Misspellings are never shown (*torii* is not "plural of torus").
  - A lemma whose tables list the form only under Internet senses gives way to another lemma (*sussing* is suss "figure out", not sus "suspend an account").
  - A **second lemma** is shown only if it is a common word (*does*: plural of doe; not *has*: plural of ha).
  - **The label comes from the lemma's tables** when they say more (*wrestles*: 3rd person singular / plural; *forswore*: past). The main part of speech is the one with the most current senses, so *sacraments* is "plural of sacrament", not also the 3rd person of an archaic verb. "Old 2nd person form" is used only for archaic forms (*art*, *hadst*); *were* is a past.
  - **Variants and abbreviations** on a word with its own meanings must point to a more common word and carry a spelling tag. A variant must share a part of speech with its target (*roman candle* is not a variant of the verb *Roman-candle*). Register-tagged links (Internet, slang, euphemistic…) aren't shown next to a clean one (*ICU* is not "short for I see you").
  - **Abbreviations** must spell their expansion: the letters appear in order (*sgt*: sergeant, *14th*: fourteenth), except a short list of Latin ones (*lb*, *oz*, *no.*). The expansion must be a word learners know or a common one (*BHP* is not explained as "bacteriohopanepolyol"). Expansions learners know come first (*TV*: television, not "tax value").
  - **The digest under the line** summarises the lemma for the matching part of speech only:
    - It uses the etymologies whose tables list the form (*leaved* belongs to leave "permit / sprout", not leave "depart"), and the main etymology first (*bore*: bear "carry").
    - For a plural, it uses a countable noun sense (*contents*: "nội dung", not content "satisfaction").
    - The Vietnamese line is FVDP's groups for that part of speech in FVDP's own order (*laid*: lay "xếp, để, đặt", not the intransitive "nằm" first). Vietnamese that stands on its own (see Homographs) is used only when the form belongs to every etymology.
    - The English line must say what the Vietnamese line's first meaning says. That is confirmed one of two ways:
      - the sense's own Wiktionary translations include a whole term of that meaning, classifiers aside (*arrested*: "bắt giữ" → "To seize (someone) with the authority of the law", not the first sense "to stop a process"; *cats*: "con mèo" ↔ "mèo");
      - or one of the first three usable senses of an etymology translates back into it through the dictionary: a content word in the gloss's defining head has a Vietnamese term that is a whole term of the meaning (*reabsorbs*: "To absorb again" → absorb "hút" = "hút lại"; *pilots*: "a person who steers a ship" → "hoa tiêu"). Whole terms only, so *receipts* "công thức" (recipe) is not matched by "công nhận" + "thức". Words from a subordinate clause don't count (*lamping* "to hunt at night using a lamp, during which bright lights…" ≠ "chiếu sáng"), nor do words of the headword's own family when the gloss has others (*broadcasters* "a machine used to broadcast seeds" ≠ "người nói chuyện trên đài phát thanh").
      
      Otherwise only the Vietnamese is shown, even when the etymology has a single sense: Wiktionary's sense may not be the one FVDP translates (*snailing*: "bắt ốc sên" ≠ "to move very slowly"). With no Vietnamese line, the English line is the first current sense, never a historical one (*album* is not "In Ancient Rome, a white tablet"). On samples, about 55–60% of lines carry an English line, 85–90% a Vietnamese one, and under 1% neither.
    - It never uses a vulgar, slang, offensive, sexual or obsolete sense, or a gloss that is itself a pointer ("US spelling of randomise", "dạng thay thế của wind chimes"). A dated, rare or derogatory sense may stand in (*gamp*: umbrella).
    - An etymology whose first sense is a pointer is mainly a variant, so its other senses are fringe and are skipped (*sussing*: sus is "alternative spelling of suss"; its "suspend an account" sense is not the digest).

**Vietnamese–English, EVE-VA** (`export_reverse.py`).
- **Keys** are short Vietnamese equivalents:
  - each learner sense's equivalents, split at ";" with hints in parentheses left out ("chuột (máy tính)" is found under "chuột");
  - for words without a learner layer, Wiktionary's translation-table terms.

  FVDP's meanings aren't keys: they are explanations ("cái đại khái giống như, cái gần giống"), not equivalents.
- **Order.** An article lists up to 20 English words:
  1. words a learner knows first (A1–B2, or Zipf ≥ 4 without a level, like *give up*), then advanced ones, then the rest;
  2. within each band, words whose main sense has the key as its first equivalent come first;
  3. then CEFR level and frequency.

  Level and frequency alone put *bin* ("gạt bỏ; từ bỏ", a minor verb sense) before *abandon* under "từ bỏ"; fit alone put *relinquish*, *waive* and *renounce* first.

`verify_stardict.py` reads each build back the way a client would: sort order, counts, synonym ordinals and dictzip chunks. Every lite article is also checked to parse as XML, because CrossInk falls back to plain text on malformed HTML. It also checks the entries that have broken before: *love* leads its group, *December* has "tháng mười hai", *lead* shows both pronunciations, words with a borrowed frequency show none (*laval*), the learner layer is above the full entry and always labelled AI, and EVE-VA puts *abandon* first under "từ bỏ".

## Reproducing

```bash
make                       # downloads sources on first run, then parse → merge → export → verify → zip
make collocations                        # this release: shard 000_00000 of each corpus, 35M words each (~5 h on an M-series GPU)
make collocations WIKI_SHARDS="000_00000 000_00001" COLLOC_WORDS=50000000   # more data
```

The learner layer is read from `sources/ai/`; writing it again needs the Claude CLI (`claude -p`) and, for the Codex review, the Codex CLI:

```bash
python scripts/ai_learner.py show stepmother                                   # what the model sees for one word
python scripts/ai_learner.py run sources/ai/ai-cefr.txt sources/ai/learner.jsonl --model opus --batch 5 --jobs 8
python scripts/ai_review.py sources/ai/learner.jsonl 99999 build/review-all.json --engine opus --jobs 6
python scripts/ai_learner.py run WRONG.txt sources/ai/learner-fixes.jsonl --model opus --notes build/review-all.json
```

Both scripts wait when the subscription's usage limit is reached and resume from what is already written.

Corpus parsing is the only slow step: about 5k tokens/s on an Apple-silicon GPU. Everything else runs in a few minutes. Exact source URLs and retrieval dates are in `sources/SOURCES.json` and in the dataset's `_meta` line.
