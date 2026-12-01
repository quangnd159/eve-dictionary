PY      := .venv/bin/python
INTER   := build/intermediate
FETCH   := scripts/fetch_parallel.sh
# CrossInk's own preparation tool (generates .oft/.cspt lookup accelerators)
CROSSINK_TOOLS ?= ../CrossInk/scripts/dictionary_tools.py

KAIKKI_EN := sources/kaikki-en/kaikki.org-dictionary-English.jsonl.gz
KAIKKI_VI := sources/kaikki-vi/raw-wiktextract-data.jsonl.gz
FVDP_ZIP  := sources/fvdp/AnhViet.zip
CEFR_CSV  := sources/cefr/cefrj-vocabulary-profile-1.5.csv sources/cefr/octanove-vocabulary-profile-c1c2-1.0.csv

.PHONY: all fetch dataset goldendict crossink verify zip clean
all: goldendict crossink verify zip

.venv/bin/python:
	python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt

fetch: $(KAIKKI_EN) $(KAIKKI_VI) $(FVDP_ZIP) $(CEFR_CSV)
$(KAIKKI_EN):
	mkdir -p $(@D) && $(FETCH) https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz $@ 16
$(KAIKKI_VI):
	mkdir -p $(@D) && $(FETCH) https://kaikki.org/viwiktionary/raw-wiktextract-data.jsonl.gz $@ 8
$(FVDP_ZIP):
	mkdir -p $(@D) && curl -sL -o $@ "https://sourceforge.net/projects/ovdp/files/Stardict/English/AnhViet.zip/download" \
	  && unzip -o -q $@ -d sources/fvdp/AnhViet
sources/cefr/%.csv:
	mkdir -p $(@D) && curl -sL -o $@ https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/$*.csv

$(INTER)/fvdp.jsonl.gz: $(FVDP_ZIP) scripts/parse_fvdp.py | .venv/bin/python
	$(PY) scripts/parse_fvdp.py
$(INTER)/wiktionary_en.jsonl.gz: $(KAIKKI_EN) scripts/parse_wiktionary_en.py | .venv/bin/python
	$(PY) scripts/parse_wiktionary_en.py
$(INTER)/wiktionary_vi.jsonl.gz: $(KAIKKI_VI) scripts/parse_wiktionary_vi.py scripts/parse_fvdp.py | .venv/bin/python
	$(PY) scripts/parse_wiktionary_vi.py
$(INTER)/cefr.jsonl.gz: $(CEFR_CSV) scripts/parse_cefr.py | .venv/bin/python
	$(PY) scripts/parse_cefr.py

dataset/envi.sqlite: $(INTER)/fvdp.jsonl.gz $(INTER)/wiktionary_en.jsonl.gz $(INTER)/wiktionary_vi.jsonl.gz $(INTER)/cefr.jsonl.gz scripts/merge.py sources/SOURCES.json
	$(PY) scripts/merge.py
dataset: dataset/envi.sqlite

goldendict: dataset/envi.sqlite scripts/render.py scripts/stardict.py scripts/export_stardict.py
	$(PY) scripts/export_stardict.py goldendict

crossink: dataset/envi.sqlite scripts/render.py scripts/stardict.py scripts/export_stardict.py
	$(PY) scripts/export_stardict.py crossink
	@if [ -f "$(CROSSINK_TOOLS)" ]; then python3 "$(CROSSINK_TOOLS)" prep dist/crossink/EnVi; \
	 else echo "CrossInk dictionary_tools.py not found; skipping prep (set CROSSINK_TOOLS=...)"; fi

verify:
	$(PY) scripts/verify_stardict.py dist/goldendict/EnVi-Full
	$(PY) scripts/verify_stardict.py dist/crossink/EnVi

zip:
	cd dist/goldendict && rm -f EnVi-Full-goldendict.zip && zip -qr EnVi-Full-goldendict.zip EnVi-Full
	cd dist/crossink && rm -f EnVi-crossink.zip && zip -qr EnVi-crossink.zip EnVi

clean:
	rm -rf build dataset dist
