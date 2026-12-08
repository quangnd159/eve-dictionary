# Dataset schema (`dataset/eve.jsonl.gz`, `dataset/eve.sqlite`)

## JSONL
Line 1 is `{"_meta": {name, version, entries, sources[]}}`. Every other line is one headword:

```jsonc
{
  "headword": "bank",                         // case-sensitive ("March" ≠ "march")
  "ipa": {"uk": "/bæŋk/", "us": "/bæŋk/"},    // Wiktionary; vi.wiktionary IPA as fallback (never FVDP's)
                                              // {"us": …, "src": "cmudict"} = CMUdict, confirmed by a related word's Wiktionary IPA
  "audio": ["https://upload.wikimedia.org/…mp3"],
  "hyphenation": "bank",
  "cefr": {"level": "A1", "by_pos": {"noun": "A1", "verb": "A2"}, "source": ["CEFR-J 1.5"]},
  "frequency": {"zipf": 5.16, "band": 5},     // band 1–5 (wordfreq)
                                              // phrases counted in the corpora (give up): {"zipf": 4.51, "band": 4,
                                              //   "note": "phrase: counted with its forms in FineWiki and FineWeb-Edu"}
                                              // other phrases: band null, zipf = rarest token
                                              // case variants (variant_of set): {"zipf": 0.0, "band": null, "note": …}
  "tier": 1,                                  // 1 core · 2 common · 3 extended
  "pos": [                                    // one block per part of speech / etymology, CEFR-tagged first
    {
      "pos": "noun",                          // canonical English POS
      "cefr": "A1",
      "ety_n": "1",                           // Wiktionary etymology number (homographs)
      "ipa": {"uk": "/liːd/", "us": "/lid/"},  // only on heteronyms (lead, present, close), whose blocks differ
      "source": ["wiktionary-en", "fvdp"],
      "forms": {"plural": "banks"},           // keys: plural, 3sg, ing, past, pp, comparative, superlative
      "senses": [
        {
          "gloss": "A branch office of such an institution.",
          "parent": "…",                      // parent gloss for sub-senses
          "tags": ["countable"],              // usage labels (transitive, informal, obsolete, US…)
          "topics": ["finance"],
          "examples": [{"text": "…", "bold": [[3, 7]], "translation": "…"}],
          "synonyms": ["…"], "antonyms": ["…"],
          "vi": ["ngân hàng", "nhà băng"],    // Vietnamese equivalents aligned to this sense: Wiktionary
                                              // translations, then FVDP meanings the AI matched to it (enrich_ai.py)
          "vi_examples": [{"en": "…", "vi": "…"}]  // FVDP's examples for those meanings
        }
      ],
      "vi": [                                 // Vietnamese meanings for this POS
        {"pos_vi": "danh từ", "source": "fvdp", "order": 0,   // order: position of the group in the source entry
         "meanings": [{"vi": "nhà ngân hàng", "examples": [{"en": "…", "vi": "…"}]}]}
      ],                                      // a block with "vi" but no "senses" holds Vietnamese that no
                                              // etymology of that POS confirms (see BUILD.md, Homographs)
      "vi_other": ["…"],                      // Wiktionary translations that could not be aligned
      "examples_vi": [                        // Tatoeba EN–VI sentence pairs (lemma-checked, homograph-resolved)
        {"en": "Let's discuss it together before reaching a decision.", "vi": "…",
         "bold": [[44, 52]], "src": "tatoeba", "id": [13451445, 7884851]}   // id = [English, Vietnamese] sentence ids
      ],
      "synonyms": [], "antonyms": [], "derived": [], "related": [],   // synonyms: WordNet-confirmed
      "etymology": "…"
    }
  ],
  "learner": [                                 // AI-written (Claude), labelled AI wherever shown; core words and
    {"pos": "noun",                           // phrases. The senses a learner needs, most common first
     "def": "a type or group of people or things that are similar in some way",   // new plain-English definition
     "grammar": "[C]", "label": "informal",   // optional
     "vi": "loại; kiểu; thứ",
     "ex": {"en": "What kind of music do you like?", "vi": "Bạn thích loại nhạc nào?", "bold": [[5, 9]]}}
  ],
  "idioms": [{"phrase": "to break the bank", "meanings": [{"vi": "…", "examples": []}]}],
  "family": [{"word": "decide", "pos": "verb"}], // word family: Open English WordNet derivations sharing a stem
  "collocations": {                              // corpus collocations, by POS, then pattern
    "noun": {"verb + {w}": [
      {"w": "make", "pos": "verb", "ld": 10.9,     // ld = logDice (pooled)
       "f": [412, 389], "docs": [371, 352],        // counts / documents in [FineWiki, FineWeb-Edu]
       "ex": {"text": "…", "bold": [[…]], "src": "finewiki"}},
      …],
     "adj + {w}": [                               // on "affair": shown as the whole phrase,
      {"w": "internal", "show": "internal affairs", …}]}}, // because the pair is ≥ 90% plural
                                                   // on "analyze", "{w} + noun":
                                                   //   {"w": "datum", "show": "data", "link": "data"}
                                                   // show: display text when it differs from w;
                                                   // link: entry to open when w is a lemmatiser slip
  "phrases": ["bank account", "bank holiday"],   // multi-word headwords starting with this word
  "form_of": [{"lemma": "go", "tags": "past"}],  // this word is an inflection/variant of …
  "lookup_forms": ["banks", "banked", "banking"],// inflections that resolve to this entry
                                                   // "claimed_forms": the lookup_forms that only another page
                                                   // links here, not the lemma's own (on tell: ["toll", …])
  "case_variants": ["Love", "LoVe"],            // on the main variant: the other spellings, in display order
  "variant_of": "love",                         // on the others: the main variant, which holds the frequency
  "sources": ["cefr", "fvdp", "tatoeba", "wiktionary-en"]
}
```

Keys whose value would be empty are omitted.

## SQLite
- `meta(key, value)`: `info` holds the `_meta` JSON
- `entries(headword PRIMARY KEY, tier, cefr, zipf, data)`: `data` is the JSON object above. Indexed on `tier` and `lower(headword)`
- `forms(form, lemma, tags, kind)`: inflected or alternative form → lemma (`kind` is `form` or `alt`). Indexed on `form`

```sql
-- all B1 verbs with their Vietnamese meanings
SELECT headword, json_extract(data, '$.pos[0].vi[0].meanings[0].vi')
FROM entries WHERE cefr = 'B1' AND json_extract(data, '$.pos[0].pos') = 'verb';
```
