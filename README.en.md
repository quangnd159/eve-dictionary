# EVE - từ điển Anh Anh Việt

*[Tiếng Việt](README.md) · English*

An English–English–Vietnamese learner's dictionary compiled from open sources, with a Vietnamese–English dictionary (**EVE-VA**). Every entry combines:

- **Common meanings** (labelled **AI**) at the top of 22,067 core words and phrases: the senses a learner needs, most common first, each with a plain-English definition, grammar and register labels ([C], [T], informal…), Vietnamese equivalents, and an example sentence with its translation. Claude wrote this layer from Wiktionary and FVDP. Every answer is checked automatically, then judged independently by another model: Opus re-read all 28,975 senses of the CEFR words and found 0.2% wrong (since rewritten), and Codex found none wrong in a 50-word sample. The full Wiktionary and FVDP content follows below it
- **FVDP sorted out**: while writing that layer, Claude also says which English sense each FVDP meaning translates. 45,479 FVDP meanings moved onto their sense, 1,894 had a garbled part cut off, and 1,404 that were garbled or another word's were dropped
- **Vietnamese–English (EVE-VA)**: look up "lối sống" and find *lifestyle*; "từ bỏ" gives *abandon*, *resign*, *give up*… 63,152 entries, built from the common-meanings layer (labelled AI) and Wiktionary's translation tables. Each English word shows its part of speech, CEFR level and the definition of that sense
- **English definitions** with usage labels (tr./intr., C/U, informal, obsolete…), examples with the headword in bold, synonyms/antonyms, derived terms and etymology (Wiktionary)
- **Vietnamese meanings** by part of speech, with bilingual examples and idioms (thành ngữ), from FVDP/OVDP with vi.wiktionary as a fallback
- **Per-sense Vietnamese equivalents** (`→ ngân hàng`) taken from Wiktionary translation tables and aligned to the matching English sense
- **UK / US IPA**, **CEFR level** per part of speech (CEFR-J A1–B2 + Octanove C1–C2), and a **frequency band** (1–5, from wordfreq). Heteronyms show the right pronunciation on each part: *lead* /lɛd/ (the metal), /ˈliːd/ (to lead)
- **Inflection handling**: in GoldenDict, `went`, `children`, `ran` open an article that says *past of go [A1]* with a short Vietnamese and English digest and a link to the lemma. On CrossInk, which cannot follow links, `cats`, `went`, `children` open the full lemma article under a "→ cat" line, and forms with meanings of their own (`taken`, `disgusting`) show those first, then the lemma's article
- **One article per spelling**: *love*, *Love* and *LoVe* open one article, with the spelling people actually use first. That is measured by how often each spelling appears mid-sentence in two large corpora (*Japan* 53,576 times, *japan* 70), so *LoVe*, a TV fan term, no longer comes first or claims to be "very common"
- **Homograph alignment**: FVDP meanings are attached to the right etymology (*bank* money → "ngân hàng", *bank* river → "đê, bờ")
- **Bilingual example sentences** from Tatoeba, written by native speakers, attached to the right part of speech and homograph (*"Let's discuss it together before reaching a **decision**." / "Chúng ta hãy cùng nhau thảo luận trước khi đưa ra quyết định."*)
- **Collocations** mined from two independent corpora (Wikipedia and FineWeb-Edu): *verb + problem: solve, address, pose, overcome*; *adj + rain: heavy, torrential*; *depend + on*. Each comes with a real example sentence. 45,022 collocations on 8,045 entries. A hand audit of 300 random displayed items found 1 wrong and 7 weak, giving **99.7%** precision (97.3% if weak items count as errors). Every verdict is in [docs/collocation-audit.md](docs/collocation-audit.md)
- **Word families** (*decide → decision, decisive*) from Open English WordNet, and **WordNet-confirmed synonyms**
- **US IPA for inflected and derived words** (*smiled*, *additionally*) from CMUdict, used only when Wiktionary's IPA for the base word confirms it
- **Phrases ranked by real use**: wordfreq has no counts for phrases, so *give up*, *look after* and *take part* used to sit in the extended tier with no Vietnamese. Each phrase is now counted with its forms (*gave up*, *giving up*) in two corpora; 3,797 phrases are core words

Every addition is filtered for correctness first. The rules and measured accuracy are in [docs/BUILD.md](docs/BUILD.md).

## Download

Ready-to-use builds are on the [Releases page](https://github.com/quangnd159/eve-dictionary/releases/latest): `EVE-stardict.zip` (GoldenDict, KOReader and other desktop readers), `EVE-stardict-lite.zip` (CrossInk / CrossPoint), `EVE-licorice.zip` and `EVE-VA-licorice.zip` (Xteink's stock Licorice firmware) and `eve.jsonl.gz` (the full dataset, for building other formats). The first two zips hold two folders each: `EVE` (English–English–Vietnamese) and `EVE-VA` (Vietnamese–English). The Licorice zips hold one each.

## Outputs

| Target | Folder | Size | Contents |
|---|---|---|---|
| StarDict (full): GoldenDict, GoldenDict-ng, KOReader… | `dist/stardict/EVE/`, `dist/stardict/EVE-VA/` (zip: `EVE-stardict.zip`) | 133 MB + 8 MB (zip 135 MB) | 683k headwords, `.syn` with 528k inflected forms, dictzip, typeset HTML (inline styles, so it never affects other dictionaries), clickable cross-links |
| StarDict lite: CrossInk / CrossPoint Reader and other small e-readers | `dist/stardict-lite/EVE/`, `dist/stardict-lite/EVE-VA/` (zip: `EVE-stardict-lite.zip`) | 257 MB + 23 MB (zip 70 MB) | 659k articles + 552k index rows for inflected forms and other spellings that open the lemma's article, uncompressed `.dict`, pre-built `.oft`/`.cspt` accelerators, e-ink layout built from what CrossInk renders (bold/underlined headings, numbered English senses, bulleted Vietnamese, indented examples) |
| StarDict for Xteink's stock firmware (XTOS Licorice, X4 Pro), through the Dictionary mini app | `dist/stardict-licorice/EVE/`, `dist/stardict-licorice/EVE-VA/` (zips: `EVE-licorice.zip`, `EVE-VA-licorice.zip`) | 91 MB + 23 MB (zips 28 + 5 MB) | 304k words, plain-text articles of at most 1,500 characters: the learner layer first, the full senses and examples given up first when an entry is long. Inflected forms (*went*, *cats*) say what they are a form of, with the lemma's main meaning. English-only rare words are left out. Converts to 385 + 69 of the app's files (it holds 512) |
| Canonical dataset | `dataset/eve.jsonl.gz`, `dataset/eve.sqlite` | 100 MB / 632 MB | Source of truth for every export. See [docs/SCHEMA.md](docs/SCHEMA.md) |

The lite folder is bigger on disk than the full one even though it has less content. The full build compresses its articles with dictzip. The lite build stores them uncompressed, so the e-reader can read an article straight from the SD card without unpacking it in its small memory. It also stores a second copy of the lemma's article for about 9,000 inflected forms with meanings of their own (*taken*, *disgusting*), because CrossInk can't follow links. Because uncompressed text zips well, the lite download is still the smaller one: about 70 MB against 135 MB.

### Install in GoldenDict
1. Unzip `dist/stardict/EVE-stardict.zip` into a folder GoldenDict scans (Edit → Dictionaries → Sources → Files, tick *Recursive*).
2. Rescan. Two dictionaries appear: **"EVE - từ điển Anh Anh Việt"** and **"EVE - từ điển Việt Anh"**.

### Install on CrossInk (Xteink X3/X4)
1. Copy the **folder** `dist/stardict-lite/EVE/` to the SD card as `/.dictionaries/EVE/` (or `/dictionaries/EVE/`; don't nest it as `EVE/EVE`). For Vietnamese–English, also copy `EVE-VA/` as `/.dictionaries/EVE-VA/`.
2. On the device, go to **Settings → Reader → Dictionary → EVE - từ điển Anh Anh Việt** (or **EVE - từ điển Việt Anh** when reading Vietnamese books).
3. **For exact IPA, install an SD-card dictionary font.** The built-in fonts cover Vietnamese but not IPA symbols (ə, ʃ, ŋ, ˈ…), so CrossInk shows ASCII lookalikes instead (ʃ → sh, ə → e). Download a font with pronunciation symbols from [Inky → Downloads](https://inky.crossink.dev/#downloads), unzip it into `/.fonts/`, then pick it under **Settings → Reader → Font Options** (dictionary font).

The lite build already contains the `.oft`/`.cspt` files that CrossInk's `dictionary_tools.py prep` (or Inky) would generate, so lookups are fast from the first use. Upstream CrossPoint 1.5+ also reads StarDict and should accept the same folder, but only the CrossInk tooling has been used to test it.

### Install on Xteink's stock firmware (XTOS Licorice, X4 Pro)
Licorice looks words up through the [Dictionary mini app](https://github.com/omer-faruq-xteink/touch-licorice-apps), which reads its own text format, not StarDict directly.
1. Install the Dictionary app (`dict.xtapp`).
2. Give `EVE-licorice.zip` (and `EVE-VA-licorice.zip`) to the app's [converter page](https://omer-faruq-xteink.github.io/touch-licorice-apps/tools/dictionary/), or run its `stardict2shards.py EVE out --prefix eve` and `stardict2shards.py EVE-VA out --prefix eveva`.
3. In USB mode, copy everything in the output into `XTApps/dict/files/` on the card. Never uninstall the app: the firmware deletes that folder with it.

The app shows plain text and cuts each entry at 1,500 characters, and its folder holds 512 files of about 200 KB. So this build writes every entry to fit (see `LICORICE` in [docs/BUILD.md](docs/BUILD.md)), and is named **EVE Anh-Việt** / **EVE Việt-Anh**, short enough for the app's title bar.

## Rebuild

```bash
make            # fetch (if missing) → parse → merge → export → verify → zip   (~2 min after downloads)
make dataset    # only rebuild dataset/
make stardict-lite CROSSINK_TOOLS=/path/to/CrossInk/scripts/dictionary_tools.py
```

Requires Python 3.12 (a `.venv` with wordfreq, spaCy and its transformer model is created automatically). Collocation extraction parses corpus text with spaCy and is the only slow step (~5k tokens/s on an Apple-silicon GPU); see [docs/BUILD.md](docs/BUILD.md). The first `make` downloads ~570 MB of sources into `sources/`, using parallel range requests (`scripts/fetch_parallel.sh`).

## Architecture

How each source is used, the acceptance rules and the measured accuracy are documented in **[docs/BUILD.md](docs/BUILD.md)**.

```
sources/ ──parse_*.py, colloc_*.py──▶ build/intermediate/ ──merge.py + enrich_*.py──▶ dataset/eve.{jsonl.gz,sqlite}
                                                                                          │
                                                                        export_stardict.py + render.py profiles
                                                                                          ├─▶ dist/stardict/       (RICH)
                                                                                          ├─▶ dist/stardict-lite/  (LEAN)
                                                                        export_licorice.py + render_plain.py
                                                                                          └─▶ dist/stardict-licorice/  (LICORICE)
```

- `parse_fvdp.py`: parses the OVDP Anh-Việt StarDict markup (`@ * - = !`), drops corrupted lines and merges duplicate headwords
- `fvdp_repair.py`: restores the two stretches of FVDP that lost "ả", "ơ" and "ã", and drops article endings cut off mid-word
- `parse_wiktionary_en.py`: condenses 1.5M Wiktextract records: senses, examples, IPA, forms, translations
- `parse_wiktionary_vi.py`: English entries from Vietnamese Wiktionary
- `parse_cefr.py`: CEFR-J + Octanove lists, levels by part of speech
- `parse_tatoeba.py`: EN–VI sentence pairs from native speakers, without maintenance tags, parsed with spaCy
- `parse_oewn.py`: Open English WordNet derivation links and synsets
- `case_counts.py`: how often each spelling is used mid-sentence in the corpora (*Japan* vs *japan*), which decides the order of case variants
- `colloc_extract.py` / `colloc_score.py`: dependency-parsed corpus pairs → collocations validated in two corpora
- `merge.py`: one record per headword; aligns translations to senses and FVDP groups to etymologies; assigns tiers; builds the forms index; then runs the `enrich_*` steps:
  - `enrich_cleanup.py`: removes non-examples; keeps only WordNet-confirmed synonyms and common derived terms
  - `enrich_examples.py`: attaches Tatoeba sentences to the right headword, part of speech and homograph
  - `enrich_ipa.py` + `cmudict_ipa.py`: fills missing US IPA from CMUdict, only when a related word confirms it
  - `enrich_family.py`: word families (decide → decision, decisive)
  - `enrich_collocations.py`: attaches collocations whose two words are both common EVE entries
  - `enrich_ai.py`: attaches the common-meanings layer (AI) and moves FVDP meanings onto their sense, trims garbled parts and drops wrong ones
- `phrase_counts.py`: counts each phrase with its forms in the two corpora, to rank phrases
- `ai_learner.py`: Claude writes the common-meanings layer for each core word; every answer is checked automatically. Answers are kept in `sources/ai/`, so a rebuild needs no AI calls
- `ai_review.py`: another model (Codex, or another Claude model) judges each sense ok / minor / wrong; words judged wrong are rewritten with the reviewer's notes
- `export_reverse.py`: the Vietnamese–English dictionary EVE-VA
- `render.py`: HTML profiles (`RICH`, `LEAN`). Sense, example, synonym and collocate limits are fields on `Profile`
- `stardict.py`: dependency-free StarDict writer (idx/syn/ifo, dictzip with random-access table)
- `verify_stardict.py`: re-reads the output as a client would (sort order, counts, syn ordinals, dictzip chunk decoding), and checks entries that have broken before (*love* leads its group, *December* has "tháng mười hai", *lead* shows both pronunciations)

### Adding another format
Read `dataset/eve.sqlite` (or stream `eve.jsonl.gz`) and write an exporter beside `export_stardict.py`. Good next candidates are Kindle (KF8 dictionary), Kobo (dicthtml), Yomitan (JSON), MDict (`.mdx`) and Anki decks built from tier 1 + CEFR. To reuse the HTML, call `render(entry, profile, lookup)` with a new `Profile`.

### Tiers (used to decide which words get collocations, word families and CMUdict pronunciations)
| Tier | Rule | Count |
|---|---|---|
| 1 core | in a CEFR list, or single word with Zipf ≥ 3, or a phrase with corpus Zipf ≥ 3.5 | 31,387 |
| 2 common | single word with Zipf ≥ 1.5, or a phrase with corpus Zipf ≥ 2.5 or with both English and Vietnamese content | 104,841 |
| 3 extended | has English definitions or general Vietnamese meanings | 546,927 |

A phrase's Zipf comes from how often it (with its forms) appears as contiguous words in FineWiki and FineWeb-Edu, put on wordfreq's scale by the offset measured on a sample of single words counted the same way: *in order to* 5.41, *give up* 4.51, *look after* 3.99. 
wordfreq ignores case and strips symbols, so only the main spelling of a word gets its frequency (*love*, not *LoVe*), and headwords it reads as another word get none (*A+*, *the-*, *-like*). A word the corpora almost only use in a spelling EVE lacks gets only its own share: *nyc* (texting for "nice") had *NYC*'s frequency and was a core word; 2,424 entries are recalculated this way. Both builds have the same headwords. FVDP's specialist glossaries (kinh tế, kỹ thuật…) are not used: in a hand check, about one in eight terms was wrong or doubtful. See [docs/BUILD.md](docs/BUILD.md).

## Sources & licences

| Source | Licence | Used for |
|---|---|---|
| English Wiktionary via [Wiktextract/kaikki.org](https://kaikki.org/dictionary/English/) | CC BY-SA 4.0 / GFDL | definitions, examples, IPA, forms, synonyms, etymology, per-sense Vietnamese |
| Vietnamese Wiktionary via [kaikki.org](https://kaikki.org/viwiktionary/) | CC BY-SA 4.0 / GFDL | fallback Vietnamese meanings |
| [FVDP / OVDP Anh-Việt](https://sourceforge.net/projects/ovdp/) (Hồ Ngọc Đức et al.) | GPL-2.0 | Vietnamese meanings, bilingual examples, idioms |
| [CEFR-J Wordlist 1.5](https://github.com/openlanguageprofiles/olp-en-cefrj) (Tono Laboratory, TUFS) | free with citation | CEFR A1–B2 |
| [Octanove Vocabulary Profile C1/C2](https://github.com/openlanguageprofiles/olp-en-cefrj) | CC BY-SA 4.0 | CEFR C1–C2 |
| [wordfreq](https://github.com/rspeer/wordfreq) | Apache-2.0 code, CC BY-SA 4.0 data | frequency bands |
| [Tatoeba](https://tatoeba.org) (EN–VI pairs by native speakers) | CC BY 2.0 FR | bilingual example sentences |
| [CMUdict](https://github.com/cmusphinx/cmudict) | BSD-2-Clause | US IPA for inflected/derived words (only when confirmed by Wiktionary) |
| [Open English WordNet 2025](https://github.com/globalwordnet/english-wordnet) | CC BY 4.0 | word families, synonym confirmation |
| [FineWiki](https://huggingface.co/datasets/HuggingFaceFW/finewiki) (English Wikipedia) | CC BY-SA 4.0 / GFDL | collocations, collocation examples, which capitalisation is usual |
| [FineWeb-Edu](https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu) | ODC-By 1.0 | collocations (second, independent corpus), which capitalisation is usual, phrase frequency |
| Claude (Anthropic), written from the sources above | released with the dataset | the common-meanings layer (labelled AI), sorting FVDP's meanings, most EVE-VA keys. Kept separately in `sources/ai/` |

**Code:** the build scripts and docs are MIT-licensed (see [LICENSE](LICENSE)).

**Dictionary content:** the built dictionaries and dataset combine GPL-2.0 and CC BY-SA material. Personal use is fine. If you redistribute it, keep these attributions, ship this README, and offer the build scripts and sources. `sources/SOURCES.json` records exact URLs and retrieval dates, and the dataset's first line (`_meta`) embeds the same information.

## Known limitations
- FVDP dates from the 2000s. Some glosses are old-fashioned, and some source text is damaged: two stretches lost three letters (repaired where the repair is clear, otherwise dropped), and some lines are cut off or garbled (dropped). Its pronunciations are not used at all: about one in five sampled was wrong or garbled, so a word without a Wiktionary or confirmed CMUdict pronunciation shows none.
- The common-meanings layer is written by AI and can be wrong. The measured error rate is low (0.2% when Opus re-read every CEFR word, none in Codex's 114-sense sample), but about 11–14% of senses were judged "minor": understandable, with a translation or example that could be more natural (*travesty of justice*: "trò hề công lý"). The layer covers 22,067 core words and phrases; inflections (*went*, *edges*) use their lemma's, and proper names and symbols have none. Core words outside the CEFR lists were written with Sonnet and have not had the full re-read the CEFR words had.
- Every CEFR word now has Vietnamese, including the 197 FVDP lacks (*burger*, *lifestyle*, *strongly*, *teaspoon*), but for those the Vietnamese comes only from the AI layer.
- When FVDP's Vietnamese can't be matched to one of Wiktionary's etymologies with evidence, it stands in its own block without English beside it (the first *lead* noun block).
- CEFR covers about 8.8k headwords. No level is estimated for words outside those lists.
- Wiktionary's sense lists are exhaustive. The lite build shows the first 8 senses per part of speech, skips obsolete/archaic senses when common ones exist, and notes "+N more senses".
- Per-sense Vietnamese alignment matches translation-table glosses by word overlap, which is usually right but not always.
