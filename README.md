# EVE - từ điển Anh Anh Việt

An English–English–Vietnamese learner's dictionary compiled from open sources. Every entry combines:

- **English definitions** with usage labels (tr./intr., C/U, informal, obsolete…), examples with the headword in bold, synonyms/antonyms, derived terms and etymology (Wiktionary)
- **Vietnamese meanings** by part of speech, with bilingual examples, idioms (thành ngữ) and specialist terms (kinh tế, kỹ thuật, y học, xây dựng…) (FVDP/OVDP, with vi.wiktionary as a fallback)
- **Per-sense Vietnamese equivalents** (`→ ngân hàng`) taken from Wiktionary translation tables and aligned to the matching English sense
- **UK / US IPA**, **CEFR level** per part of speech (CEFR-J A1–B2 + Octanove C1–C2), and a **frequency band** (1–5, from wordfreq)
- **Inflection handling**: `went`, `children`, `ran` open an article that says *past of go [A1]* with a short Vietnamese and English digest of the lemma
- **Homograph alignment**: FVDP meanings are attached to the right etymology (*bank* money → "ngân hàng", *bank* river → "đê, bờ")

## Download

Ready-to-use builds are on the [Releases page](https://github.com/quangnd159/eve-dictionary/releases/latest): `EVE-stardict.zip` (GoldenDict, KOReader and other desktop readers), `EVE-stardict-lite.zip` (CrossInk / CrossPoint) and `eve.jsonl.gz` (the full dataset, for building other formats).

## Outputs

| Target | Folder | Size | Contents |
|---|---|---|---|
| StarDict (full): GoldenDict, GoldenDict-ng, KOReader… | `dist/stardict/EVE/` (zip: `EVE-stardict.zip`) | 146 MB | 942k headwords (incl. 255k specialist-only terms), `.syn` with 526k inflected forms, dictzip, typeset HTML (inline styles, so it never affects other dictionaries), clickable cross-links |
| StarDict lite: CrossInk / CrossPoint Reader and other small e-readers | `dist/stardict-lite/EVE/` (zip: `EVE-stardict-lite.zip`) | 220 MB | 687k headwords (tiers 1–3) + 528k inflected-form index rows, uncompressed `.dict`, pre-built `.oft`/`.cspt` accelerators, e-ink layout built from what CrossInk renders (bold/underlined headings, numbered English senses, bulleted Vietnamese, indented examples) |
| Canonical dataset | `dataset/eve.jsonl.gz`, `dataset/eve.sqlite` | 113 MB / 693 MB | Source of truth for every export. See [docs/SCHEMA.md](docs/SCHEMA.md) |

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

Requires Python 3.11+ (a `.venv` with `wordfreq` is created automatically). The first `make` downloads ~570 MB of sources into `sources/`, using parallel range requests (`scripts/fetch_parallel.sh`).

## Architecture

```
sources/ ──parse_*.py──▶ build/intermediate/*.jsonl.gz ──merge.py──▶ dataset/eve.{jsonl.gz,sqlite}
                                                                         │
                                                       export_stardict.py + render.py profiles
                                                                         ├─▶ dist/stardict/       (RICH profile)
                                                                         └─▶ dist/stardict-lite/  (LEAN profile)
```

- `parse_fvdp.py`: parses the OVDP Anh-Việt StarDict markup (`@ * - = !`), drops corrupted lines and merges duplicate headwords
- `parse_wiktionary_en.py`: condenses 1.5M Wiktextract records: senses, examples, IPA, forms, translations
- `parse_wiktionary_vi.py`: English entries from Vietnamese Wiktionary
- `parse_cefr.py`: CEFR-J + Octanove lists, levels by part of speech
- `merge.py`: one record per headword; aligns translations to senses and FVDP groups to etymologies; assigns tiers; builds the forms index
- `render.py`: HTML profiles (`RICH`, `LEAN`). Sense, example and synonym limits are fields on `Profile`
- `stardict.py`: dependency-free StarDict writer (idx/syn/ifo, dictzip with random-access table)
- `verify_stardict.py`: re-reads the output as a client would (sort order, counts, syn ordinals, dictzip chunk decoding)

### Adding another format
Read `dataset/eve.sqlite` (or stream `eve.jsonl.gz`) and write an exporter beside `export_stardict.py`. Good next candidates are Kindle (KF8 dictionary), Kobo (dicthtml), Yomitan (JSON), MDict (`.mdx`) and Anki decks built from tier 1 + CEFR. To reuse the HTML, call `render(entry, profile, lookup)` with a new `Profile`.

### Tiers (used to pick what each export contains)
| Tier | Rule | Count |
|---|---|---|
| 1 core | in a CEFR list, or single word with Zipf ≥ 3 | 34,244 |
| 2 common | single word with Zipf ≥ 1.5, or a phrase with both English and Vietnamese content | 93,407 |
| 3 extended | has English definitions or general Vietnamese meanings | 559,657 |
| 4 specialist | only FVDP specialist-field terms | 254,887 |

The full StarDict build has tiers 1–4. The lite build has tiers 1–3.

## Sources & licences

| Source | Licence | Used for |
|---|---|---|
| English Wiktionary via [Wiktextract/kaikki.org](https://kaikki.org/dictionary/English/) | CC BY-SA 4.0 / GFDL | definitions, examples, IPA, forms, synonyms, etymology, per-sense Vietnamese |
| Vietnamese Wiktionary via [kaikki.org](https://kaikki.org/viwiktionary/) | CC BY-SA 4.0 / GFDL | fallback Vietnamese meanings |
| [FVDP / OVDP Anh-Việt](https://sourceforge.net/projects/ovdp/) (Hồ Ngọc Đức et al.) | GPL-2.0 | Vietnamese meanings, bilingual examples, idioms, specialist terms |
| [CEFR-J Wordlist 1.5](https://github.com/openlanguageprofiles/olp-en-cefrj) (Tono Laboratory, TUFS) | free with citation | CEFR A1–B2 |
| [Octanove Vocabulary Profile C1/C2](https://github.com/openlanguageprofiles/olp-en-cefrj) | CC BY-SA 4.0 | CEFR C1–C2 |
| [wordfreq](https://github.com/rspeer/wordfreq) | Apache-2.0 code, CC BY-SA 4.0 data | frequency bands |

**Code:** the build scripts and docs are MIT-licensed (see [LICENSE](LICENSE)).

**Dictionary content:** the built dictionaries and dataset combine GPL-2.0 and CC BY-SA material. Personal use is fine. If you redistribute it, keep these attributions, ship this README, and offer the build scripts and sources. `sources/SOURCES.json` records exact URLs and retrieval dates, and the dataset's first line (`_meta`) embeds the same information.

## Known limitations
- FVDP dates from the 2000s. Some glosses are old-fashioned, some IPA uses the older Jones style (FVDP IPA is only shown when Wiktionary has none), and a few source lines are corrupted (these are filtered out).
- CEFR covers about 8.8k headwords. No level is estimated for words outside those lists.
- Wiktionary's sense lists are exhaustive. The lite build shows the first 8 senses per part of speech, skips obsolete/archaic senses when common ones exist, and notes "+N more senses".
- Per-sense Vietnamese alignment matches translation-table glosses by word overlap, which is usually right but not always.
