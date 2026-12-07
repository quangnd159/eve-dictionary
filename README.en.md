# EVE - từ điển Anh Anh Việt

*[Tiếng Việt](README.md) · English*

An English–English–Vietnamese learner's dictionary compiled from open sources. Every entry combines:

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

Every addition is filtered for correctness first. The rules and measured accuracy are in [docs/BUILD.md](docs/BUILD.md).

## Download

Ready-to-use builds are on the [Releases page](https://github.com/quangnd159/eve-dictionary/releases/latest): `EVE-stardict.zip` (GoldenDict, KOReader and other desktop readers), `EVE-stardict-lite.zip` (CrossInk / CrossPoint) and `eve.jsonl.gz` (the full dataset, for building other formats).

## Outputs

| Target | Folder | Size | Contents |
|---|---|---|---|
| StarDict (full): GoldenDict, GoldenDict-ng, KOReader… | `dist/stardict/EVE/` (zip: `EVE-stardict.zip`) | 129 MB (zip 117 MB) | 683k headwords, `.syn` with 528k inflected forms, dictzip, typeset HTML (inline styles, so it never affects other dictionaries), clickable cross-links |
| StarDict lite: CrossInk / CrossPoint Reader and other small e-readers | `dist/stardict-lite/EVE/` (zip: `EVE-stardict-lite.zip`) | 245 MB (zip 59 MB) | 659k articles + 552k index rows for inflected forms and other spellings that open the lemma's article, uncompressed `.dict`, pre-built `.oft`/`.cspt` accelerators, e-ink layout built from what CrossInk renders (bold/underlined headings, numbered English senses, bulleted Vietnamese, indented examples) |
| Canonical dataset | `dataset/eve.jsonl.gz`, `dataset/eve.sqlite` | 94 MB / 609 MB | Source of truth for every export. See [docs/SCHEMA.md](docs/SCHEMA.md) |

The lite folder is bigger on disk than the full one even though it has less content. The full build compresses its articles with dictzip. The lite build stores them uncompressed, so the e-reader can read an article straight from the SD card without unpacking it in its small memory. It also stores a second copy of the lemma's article for about 9,000 inflected forms with meanings of their own (*taken*, *disgusting*), because CrossInk can't follow links. Because uncompressed text zips well, the lite download is still the smaller one: about 59 MB against 117 MB.

### Install in GoldenDict
1. Unzip `dist/stardict/EVE-stardict.zip` into a folder GoldenDict scans (Edit → Dictionaries → Sources → Files, tick *Recursive*).
2. Rescan. The dictionary is called **"EVE - từ điển Anh Anh Việt"**.

### Install on CrossInk (Xteink X3/X4)
1. Copy the **folder** `dist/stardict-lite/EVE/` to the SD card as `/.dictionaries/EVE/` (or `/dictionaries/EVE/`; don't nest it as `EVE/EVE`).
2. On the device, go to **Settings → Reader → Dictionary → EVE - từ điển Anh Anh Việt**.
3. **For exact IPA, install an SD-card dictionary font.** The built-in fonts cover Vietnamese but not IPA symbols (ə, ʃ, ŋ, ˈ…), so CrossInk shows ASCII lookalikes instead (ʃ → sh, ə → e). Download a font with pronunciation symbols from [Inky → Downloads](https://inky.crossink.dev/#downloads), unzip it into `/.fonts/`, then pick it under **Settings → Reader → Font Options** (dictionary font).

The lite build already contains the `.oft`/`.cspt` files that CrossInk's `dictionary_tools.py prep` (or Inky) would generate, so lookups are fast from the first use. Upstream CrossPoint 1.5+ also reads StarDict and should accept the same folder, but only the CrossInk tooling has been used to test it.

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
                                                                                          └─▶ dist/stardict-lite/  (LEAN)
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
- `render.py`: HTML profiles (`RICH`, `LEAN`). Sense, example, synonym and collocate limits are fields on `Profile`
- `stardict.py`: dependency-free StarDict writer (idx/syn/ifo, dictzip with random-access table)
- `verify_stardict.py`: re-reads the output as a client would (sort order, counts, syn ordinals, dictzip chunk decoding), and checks entries that have broken before (*love* leads its group, *December* has "tháng mười hai", *lead* shows both pronunciations)

### Adding another format
Read `dataset/eve.sqlite` (or stream `eve.jsonl.gz`) and write an exporter beside `export_stardict.py`. Good next candidates are Kindle (KF8 dictionary), Kobo (dicthtml), Yomitan (JSON), MDict (`.mdx`) and Anki decks built from tier 1 + CEFR. To reuse the HTML, call `render(entry, profile, lookup)` with a new `Profile`.

### Tiers (used to decide which words get collocations, word families and CMUdict pronunciations)
| Tier | Rule | Count |
|---|---|---|
| 1 core | in a CEFR list, or single word with Zipf ≥ 3 | 27,887 |
| 2 common | single word with Zipf ≥ 1.5, or a phrase with both English and Vietnamese content | 92,268 |
| 3 extended | has English definitions or general Vietnamese meanings | 563,005 |

wordfreq ignores case and strips symbols, so only the main spelling of a word gets its frequency (*love*, not *LoVe*), and headwords it reads as another word get none (*A+*, *the-*, *-like*). Both builds have the same headwords. FVDP's specialist glossaries (kinh tế, kỹ thuật…) are not used: in a hand check, about one in eight terms was wrong or doubtful. See [docs/BUILD.md](docs/BUILD.md).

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
| [FineWeb-Edu](https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu) | ODC-By 1.0 | collocations (second, independent corpus), which capitalisation is usual |

**Code:** the build scripts and docs are MIT-licensed (see [LICENSE](LICENSE)).

**Dictionary content:** the built dictionaries and dataset combine GPL-2.0 and CC BY-SA material. Personal use is fine. If you redistribute it, keep these attributions, ship this README, and offer the build scripts and sources. `sources/SOURCES.json` records exact URLs and retrieval dates, and the dataset's first line (`_meta`) embeds the same information.

## Known limitations
- FVDP dates from the 2000s. Some glosses are old-fashioned, and some source text is damaged: two stretches lost three letters (repaired where the repair is clear, otherwise dropped), and some lines are cut off or garbled (dropped). Its pronunciations are not used at all: about one in five sampled was wrong or garbled, so a word without a Wiktionary or confirmed CMUdict pronunciation shows none.
- Some core words have no Vietnamese, because FVDP predates them or lists them only under their root (*burger*, *lifestyle*, *strongly*, *teaspoon*): 197 CEFR words. They are left without Vietnamese rather than given a made-up translation.
- When FVDP's Vietnamese can't be matched to one of Wiktionary's etymologies with evidence, it stands in its own block without English beside it (the first *lead* noun block).
- CEFR covers about 8.8k headwords. No level is estimated for words outside those lists.
- Wiktionary's sense lists are exhaustive. The lite build shows the first 8 senses per part of speech, skips obsolete/archaic senses when common ones exist, and notes "+N more senses".
- Per-sense Vietnamese alignment matches translation-table glosses by word overlap, which is usually right but not always.
