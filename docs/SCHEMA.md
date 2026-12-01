# Dataset schema (`dataset/envi.jsonl.gz`, `dataset/envi.sqlite`)

## JSONL
Line 1 is `{"_meta": {name, version, entries, sources[]}}`. Every other line is one headword:

```jsonc
{
  "headword": "bank",                         // case-sensitive ("March" ≠ "march")
  "ipa": {"uk": "/bæŋk/", "us": "/bæŋk/"},    // Wiktionary; FVDP or vi.wiktionary only as fallback
  "audio": ["https://upload.wikimedia.org/…mp3"],
  "hyphenation": "bank",
  "cefr": {"level": "A1", "by_pos": {"noun": "A1", "verb": "A2"}, "source": ["CEFR-J 1.5"]},
  "frequency": {"zipf": 5.16, "band": 5},     // band 1–5; null for phrases (zipf there = rarest token)
  "tier": 1,                                  // 1 core · 2 common · 3 extended · 4 specialist-only
  "pos": [                                    // one block per part of speech / etymology, CEFR-tagged first
    {
      "pos": "noun",                          // canonical English POS
      "cefr": "A1",
      "ety_n": "1",                           // Wiktionary etymology number (homographs)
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
          "vi": ["ngân hàng", "nhà băng"]     // Vietnamese equivalents aligned to this sense
        }
      ],
      "vi": [                                 // Vietnamese meanings for this POS
        {"pos_vi": "danh từ", "source": "fvdp",
         "meanings": [{"vi": "nhà ngân hàng", "examples": [{"en": "…", "vi": "…"}]}]}
      ],
      "vi_other": ["…"],                      // Wiktionary translations that could not be aligned
      "synonyms": [], "antonyms": [], "derived": [], "related": [],
      "etymology": "…"
    }
  ],
  "idioms": [{"phrase": "to break the bank", "meanings": [{"vi": "…", "examples": []}]}],
  "specialist": [{"domain": "kinh tế", "field": "kinh tế", "terms": ["…"]}],
  "phrases": ["bank account", "bank holiday"],   // multi-word headwords starting with this word
  "form_of": [{"lemma": "go", "tags": "past"}],  // this word is an inflection/variant of …
  "lookup_forms": ["banks", "banked", "banking"],// inflections that resolve to this entry
  "sources": ["cefr", "fvdp", "wiktionary-en"]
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
