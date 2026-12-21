PY      := .venv/bin/python
INTER   := build/intermediate
FETCH   := scripts/fetch_parallel.sh
PYTHON  ?= python3.12
# CrossInk's own preparation tool (generates .oft/.cspt lookup accelerators)
CROSSINK_TOOLS ?= ../CrossInk/scripts/dictionary_tools.py

KAIKKI_EN := sources/kaikki-en/kaikki.org-dictionary-English.jsonl.gz
KAIKKI_VI := sources/kaikki-vi/raw-wiktextract-data.jsonl.gz
FVDP_ZIP  := sources/fvdp/AnhViet.zip
CEFR_CSV  := sources/cefr/cefrj-vocabulary-profile-1.5.csv sources/cefr/octanove-vocabulary-profile-c1c2-1.0.csv
TATOEBA   := $(addprefix sources/tatoeba/,vie_sentences_detailed.tsv.bz2 eng_sentences_detailed.tsv.bz2 vie-eng_links.tsv.bz2 user_languages.tar.bz2 tags.tar.bz2)
CMUDICT   := sources/cmudict/cmudict.dict
OEWN      := sources/oewn/english-wordnet-2025.xml.gz

# Collocation corpora: shards of FineWiki (English Wikipedia) and FineWeb-Edu, and tokens parsed per shard
WIKI_SHARDS  ?= 000_00000
WEB_SHARDS   ?= 000_00000
COLLOC_WORDS ?= 35000000
WIKI_PKL := $(foreach s,$(WIKI_SHARDS),build/colloc/finewiki-finewiki-en-$(s).pkl)
WEB_PKL  := $(foreach s,$(WEB_SHARDS),build/colloc/fineweb-edu-fineweb-edu-$(s).pkl)

.PHONY: all fetch dataset collocations stardict stardict-lite stardict-licorice verify zip clean
all: stardict stardict-lite stardict-licorice verify zip

.venv/bin/python:
	$(PYTHON) -m venv .venv && .venv/bin/pip install -q -r requirements.txt

fetch: $(KAIKKI_EN) $(KAIKKI_VI) $(FVDP_ZIP) $(CEFR_CSV) $(TATOEBA) $(CMUDICT) $(OEWN)
$(KAIKKI_EN):
	mkdir -p $(@D) && $(FETCH) https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz $@ 16
$(KAIKKI_VI):
	mkdir -p $(@D) && $(FETCH) https://kaikki.org/viwiktionary/raw-wiktextract-data.jsonl.gz $@ 8
$(FVDP_ZIP):
	mkdir -p $(@D) && curl -sL -o $@ "https://sourceforge.net/projects/ovdp/files/Stardict/English/AnhViet.zip/download" \
	  && unzip -o -q $@ -d sources/fvdp/AnhViet
sources/cefr/%.csv:
	mkdir -p $(@D) && curl -sL -o $@ https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/$*.csv
sources/tatoeba/vie%:
	mkdir -p $(@D) && curl -sfL -o $@ https://downloads.tatoeba.org/exports/per_language/vie/vie$*
sources/tatoeba/eng%:
	mkdir -p $(@D) && curl -sfL -o $@ https://downloads.tatoeba.org/exports/per_language/eng/eng$*
sources/tatoeba/%.tar.bz2:
	mkdir -p $(@D) && curl -sfL -o $@ https://downloads.tatoeba.org/exports/$*.tar.bz2
$(CMUDICT):
	mkdir -p $(@D) && curl -sfL -o $@ https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict
$(OEWN):
	mkdir -p $(@D) && curl -sfL -o $@ https://github.com/globalwordnet/english-wordnet/releases/download/2025-edition/english-wordnet-2025.xml.gz
sources/corpus/finewiki-en-%.parquet:
	mkdir -p $(@D) && $(FETCH) https://huggingface.co/datasets/HuggingFaceFW/finewiki/resolve/main/data/enwiki/$*.parquet $@ 12
sources/corpus/fineweb-edu-%.parquet:
	mkdir -p $(@D) && $(FETCH) https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu/resolve/main/sample/10BT/$*.parquet $@ 12

$(INTER)/fvdp.jsonl.gz: $(FVDP_ZIP) scripts/parse_fvdp.py scripts/fvdp_repair.py | .venv/bin/python
	$(PY) scripts/parse_fvdp.py
$(INTER)/wiktionary_en.jsonl.gz: $(KAIKKI_EN) scripts/parse_wiktionary_en.py | .venv/bin/python
	$(PY) scripts/parse_wiktionary_en.py
$(INTER)/wiktionary_vi.jsonl.gz: $(KAIKKI_VI) scripts/parse_wiktionary_vi.py scripts/parse_fvdp.py | .venv/bin/python
	$(PY) scripts/parse_wiktionary_vi.py
$(INTER)/cefr.jsonl.gz: $(CEFR_CSV) scripts/parse_cefr.py | .venv/bin/python
	$(PY) scripts/parse_cefr.py
$(INTER)/tatoeba.jsonl.gz: $(TATOEBA) scripts/parse_tatoeba.py | .venv/bin/python
	$(PY) scripts/parse_tatoeba.py
$(INTER)/oewn.jsonl.gz: $(OEWN) scripts/parse_oewn.py | .venv/bin/python
	$(PY) scripts/parse_oewn.py

# collocations: parse corpus shards (slow: ~5k tokens/s on Apple-silicon GPU), then score across both corpora
build/colloc/finewiki-finewiki-en-%.pkl: sources/corpus/finewiki-en-%.parquet scripts/colloc_extract.py | .venv/bin/python
	$(PY) scripts/colloc_extract.py finewiki $< $(COLLOC_WORDS) --examples
build/colloc/fineweb-edu-fineweb-edu-%.pkl: sources/corpus/fineweb-edu-%.parquet scripts/colloc_extract.py | .venv/bin/python
	$(PY) scripts/colloc_extract.py fineweb-edu $< $(COLLOC_WORDS)
# case-sensitive mid-sentence counts (Japan vs japan), ~30 s on 11 cores
$(INTER)/case_counts.json: $(INTER)/wiktionary_en.jsonl.gz $(INTER)/fvdp.jsonl.gz $(INTER)/wiktionary_vi.jsonl.gz scripts/case_counts.py
	$(PY) scripts/case_counts.py
# multi-word headwords counted with their forms (give up, gave up), ~2.5 min on 11 cores
$(INTER)/phrase_counts.json: $(INTER)/wiktionary_en.jsonl.gz scripts/phrase_counts.py
	$(PY) scripts/phrase_counts.py
$(INTER)/collocations.jsonl.gz: $(WIKI_PKL) $(WEB_PKL) scripts/colloc_score.py
	$(PY) scripts/colloc_score.py
collocations: $(INTER)/collocations.jsonl.gz

ENRICH := scripts/enrich_cleanup.py scripts/enrich_examples.py scripts/enrich_ipa.py scripts/cmudict_ipa.py \
          scripts/enrich_family.py scripts/enrich_collocations.py scripts/enrich_ai.py $(wildcard sources/ai/learner*.jsonl)
dataset/eve.sqlite: $(INTER)/fvdp.jsonl.gz $(INTER)/wiktionary_en.jsonl.gz $(INTER)/wiktionary_vi.jsonl.gz $(INTER)/cefr.jsonl.gz \
                    $(INTER)/tatoeba.jsonl.gz $(INTER)/oewn.jsonl.gz $(INTER)/collocations.jsonl.gz $(INTER)/case_counts.json $(INTER)/phrase_counts.json $(CMUDICT) \
                    scripts/merge.py $(ENRICH) sources/SOURCES.json
	$(PY) scripts/merge.py
dataset: dataset/eve.sqlite

stardict: dataset/eve.sqlite scripts/render.py scripts/stardict.py scripts/export_stardict.py scripts/export_reverse.py
	$(PY) scripts/export_stardict.py stardict
	$(PY) scripts/export_reverse.py stardict

stardict-lite: dataset/eve.sqlite scripts/render.py scripts/stardict.py scripts/export_stardict.py scripts/export_reverse.py
	$(PY) scripts/export_stardict.py stardict-lite
	$(PY) scripts/export_reverse.py stardict-lite
	@if [ -f "$(CROSSINK_TOOLS)" ]; then python3 "$(CROSSINK_TOOLS)" prep dist/stardict-lite/EVE \
	  && python3 "$(CROSSINK_TOOLS)" prep dist/stardict-lite/EVE-VA; \
	 else echo "CrossInk dictionary_tools.py not found; skipping prep (set CROSSINK_TOOLS=...)"; fi

# Xteink stock firmware (XTOS Licorice), through the Dictionary mini app's converter: plain text, 1,500 characters
stardict-licorice: dataset/eve.sqlite scripts/render.py scripts/render_plain.py scripts/stardict.py scripts/export_licorice.py scripts/export_reverse.py
	$(PY) scripts/export_licorice.py
	$(PY) scripts/export_reverse.py stardict-licorice

verify:
	$(PY) scripts/verify_stardict.py dist/stardict/EVE
	$(PY) scripts/verify_stardict.py dist/stardict-lite/EVE
	$(PY) scripts/verify_stardict.py dist/stardict/EVE-VA
	$(PY) scripts/verify_stardict.py dist/stardict-lite/EVE-VA
	$(PY) scripts/verify_stardict.py dist/stardict-licorice/EVE
	$(PY) scripts/verify_stardict.py dist/stardict-licorice/EVE-VA

zip:
	cd dist/stardict && rm -f EVE-stardict.zip && zip -qr EVE-stardict.zip EVE EVE-VA
	cd dist/stardict-lite && rm -f EVE-stardict-lite.zip && zip -qr EVE-stardict-lite.zip EVE EVE-VA
	cp docs/licorice-README.txt dist/stardict-licorice/README.txt
	cd dist/stardict-licorice && rm -f EVE-licorice.zip EVE-VA-licorice.zip \
	  && zip -qr EVE-licorice.zip EVE README.txt && zip -qr EVE-VA-licorice.zip EVE-VA README.txt

clean:
	rm -rf build dataset dist
