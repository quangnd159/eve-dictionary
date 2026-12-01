# EnVi — Anh·Anh·Việt dictionary

An English–English–Vietnamese learner's dictionary compiled from open sources. Every entry combines:

- **English definitions** with usage labels (tr./intr., C/U, informal, obsolete…), examples with the headword in bold, synonyms/antonyms, derived terms and etymology (Wiktionary)
- **Vietnamese meanings** by part of speech, with bilingual examples, idioms (thành ngữ) and specialist terms (kinh tế, kỹ thuật, y học, xây dựng…) (FVDP/OVDP, with vi.wiktionary as a fallback)
- **Per-sense Vietnamese equivalents** (`→ ngân hàng`) taken from Wiktionary translation tables and aligned to the matching English sense
- **UK / US IPA**, **CEFR level** per part of speech (CEFR-J A1–B2 + Octanove C1–C2), and a **frequency band** (1–5, from wordfreq)
- **Inflection handling**: `went`, `children`, `ran` open an article that says *past of go [A1]* with a short Vietnamese and English digest of the lemma
- **Homograph alignment**: FVDP meanings are attached to the right etymology (*bank* money → "ngân hàng", *bank* river → "đê, bờ")

## Outputs

| Target | Folder | Size | Contents |
|---|---|---|---|
| GoldenDict / GoldenDict-ng | `dist/goldendict/EnVi-Full/` (zip: `EnVi-Full-goldendict.zip`) | 122 MB | 942k headwords (incl. 255k specialist-only terms), `.syn` with 526k inflected forms, dictzip, coloured HTML, clickable cross-links |
| CrossInk / CrossPoint Reader | `dist/crossink/EnVi/` (zip: `EnVi-crossink.zip`) | 209 MB | 687k headwords + 528k inflected-form index rows, uncompressed `.dict`, pre-built `.oft`/`.cspt` accelerators, lean HTML using only tags the device renders |
| Canonical dataset | `dataset/envi.jsonl.gz`, `dataset/envi.sqlite` | 113 MB / 693 MB | Source of truth for every export. See [docs/SCHEMA.md](docs/SCHEMA.md) |

### Install in GoldenDict
1. Unzip `dist/goldendict/EnVi-Full-goldendict.zip` into a folder GoldenDict scans (Edit → Dictionaries → Sources → Files, tick *Recursive*).
2. Rescan. The dictionary is called **"EnVi Full — Anh-Anh-Việt (Wiktionary + FVDP + CEFR)"**.

### Install on CrossInk (Xteink X3/X4)
1. Copy the **folder** `dist/crossink/EnVi/` to the SD card as `/.dictionaries/EnVi/` (or `/dictionaries/EnVi/`; don't nest it as `EnVi/EnVi`).
2. On the device, go to **Settings → Reader → Dictionary → EnVi**.
3. **IPA needs an SD-card dictionary font.** The built-in fonts cover Vietnamese but not IPA symbols (ə, ʃ, ŋ, ˈ…). Download a font with pronunciation symbols from [Inky → Downloads](https://inky.crossink.dev/#downloads), unzip it into `/.fonts/`, then pick it under **Settings → Reader → Font Options** (dictionary font).

The CrossInk build already contains the `.oft`/`.cspt` files that CrossInk's `dictionary_tools.py prep` (or Inky) would generate, so lookups are fast from the first use. Upstream CrossPoint 1.5+ also reads StarDict and should accept the same folder, but only the CrossInk tooling has been used to test it.

## Rebuild

```bash
make            # fetch (if missing) → parse → merge → export → verify → zip   (~2 min after downloads)
make dataset    # only rebuild dataset/
make crossink CROSSINK_TOOLS=/path/to/CrossInk/scripts/dictionary_tools.py
```

Requires Python 3.11+ (a `.venv` with `wordfreq` is created automatically). The first `make` downloads ~570 MB of sources into `sources/`, using parallel range requests (`scripts/fetch_parallel.sh`).

## Architecture

```
sources/ ──parse_*.py──▶ build/intermediate/*.jsonl.gz ──merge.py──▶ dataset/envi.{jsonl.gz,sqlite}
                                                                         │
                                                       export_stardict.py + render.py profiles
                                                                         ├─▶ dist/goldendict/   (rich profile)
                                                                         └─▶ dist/crossink/     (lean profile)
```

- `parse_fvdp.py`: parses the OVDP Anh-Việt StarDict markup (`@ * - = !`), drops corrupted lines and merges duplicate headwords
- `parse_wiktionary_en.py`: condenses 1.5M Wiktextract records: senses, examples, IPA, forms, translations
- `parse_wiktionary_vi.py`: English entries from Vietnamese Wiktionary
- `parse_cefr.py`: CEFR-J + Octanove lists, levels by part of speech
- `merge.py`: one record per headword; aligns translations to senses and FVDP groups to etymologies; assigns tiers; builds the forms index
- `render.py`: HTML profiles (`GOLDENDICT`, `CROSSINK`). Sense, example and synonym limits are fields on `Profile`
- `stardict.py`: dependency-free StarDict writer (idx/syn/ifo, dictzip with random-access table)
- `verify_stardict.py`: re-reads the output as a client would (sort order, counts, syn ordinals, dictzip chunk decoding)

### Adding another format
Read `dataset/envi.sqlite` (or stream `envi.jsonl.gz`) and write an exporter beside `export_stardict.py`. Good next candidates are Kindle (KF8 dictionary), Kobo (dicthtml), Yomitan (JSON), MDict (`.mdx`) and Anki decks built from tier 1 + CEFR. To reuse the HTML, call `render(entry, profile, lookup)` with a new `Profile`.

### Tiers (used to pick what each export contains)
| Tier | Rule | Count |
|---|---|---|
| 1 core | in a CEFR list, or single word with Zipf ≥ 3 | 34,244 |
| 2 common | single word with Zipf ≥ 1.5, or a phrase with both English and Vietnamese content | 93,407 |
| 3 extended | has English definitions or general Vietnamese meanings | 559,657 |
| 4 specialist | only FVDP specialist-field terms | 254,887 |

GoldenDict gets tiers 1–4. CrossInk gets tiers 1–3.

## Sources & licences

| Source | Licence | Used for |
|---|---|---|
| English Wiktionary via [Wiktextract/kaikki.org](https://kaikki.org/dictionary/English/) | CC BY-SA 4.0 / GFDL | definitions, examples, IPA, forms, synonyms, etymology, per-sense Vietnamese |
| Vietnamese Wiktionary via [kaikki.org](https://kaikki.org/viwiktionary/) | CC BY-SA 4.0 / GFDL | fallback Vietnamese meanings |
| [FVDP / OVDP Anh-Việt](https://sourceforge.net/projects/ovdp/) (Hồ Ngọc Đức et al.) | GPL-2.0 | Vietnamese meanings, bilingual examples, idioms, specialist terms |
| [CEFR-J Wordlist 1.5](https://github.com/openlanguageprofiles/olp-en-cefrj) (Tono Laboratory, TUFS) | free with citation | CEFR A1–B2 |
| [Octanove Vocabulary Profile C1/C2](https://github.com/openlanguageprofiles/olp-en-cefrj) | CC BY-SA 4.0 | CEFR C1–C2 |
| [wordfreq](https://github.com/rspeer/wordfreq) | Apache-2.0 code, CC BY-SA 4.0 data | frequency bands |

The compiled dictionary combines GPL-2.0 and CC BY-SA material. Personal use is fine. If you redistribute it, keep these attributions, ship this README, and offer the build scripts and sources. `sources/SOURCES.json` records exact URLs and retrieval dates, and the dataset's first line (`_meta`) embeds the same information.

## Known limitations
- FVDP dates from the 2000s. Some glosses are old-fashioned, some IPA uses the older Jones style (FVDP IPA is only shown when Wiktionary has none), and a few source lines are corrupted (these are filtered out).
- CEFR covers about 8.8k headwords. No level is estimated for words outside those lists.
- Wiktionary's sense lists are exhaustive. The CrossInk profile shows the first 8 senses per part of speech, skips obsolete/archaic senses when common ones exist, and notes "+N more senses".
- Per-sense Vietnamese alignment matches translation-table glosses by word overlap, which is usually right but not always.
