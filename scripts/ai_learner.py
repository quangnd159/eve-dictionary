"""Write EVE's learner layer with a language model: the senses a learner needs, in plain English, with Vietnamese.

    python scripts/ai_learner.py show WORD                      print the model's input for one word
    python scripts/ai_learner.py run WORDS.txt OUT.jsonl [--model sonnet] [--batch 6] [--jobs 4] [--notes REVIEW.json]

The model sees the word's English Wiktionary senses (ids n1.3 = block 1, sense 3) and the Vietnamese meanings EVE
already has from FVDP and Vietnamese Wiktionary (ids f0.2). It returns:
  senses  the senses a learner needs, most common first: refs to the Wiktionary senses each one covers, a new
          plain-English definition, grammar and register labels, Vietnamese equivalents, one example with its
          Vietnamese translation
  fvdp    for each FVDP meaning: the Wiktionary sense it translates, "none" (valid, but not in Wiktionary's list)
          or "wrong" (garbled, another word's meaning, or a mistranslation)
Every answer is checked (refs exist and match the part of speech, the example uses the word, the Vietnamese is
Vietnamese); a word that fails is asked again once with the errors, then left out. Refs are saved as the Wiktionary
gloss and FVDP text they point to, so the layer still attaches after the sources are rebuilt.
Words already in OUT are skipped, so a run can be stopped and resumed.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from common import DATASET, INTER

PROMPT_VERSION = "learner-4"
DB = INTER / "pre_ai.sqlite"  # entries before the AI step; merge.py writes it
VI_LETTERS = re.compile(r"[đĐơƠưƯăĂâÂêÊôÔÀ-ÃÈ-ÊÌÍÒ-ÕÙÚÝ"
                        r"à-ãè-êìíò-õùúýẠ-ỹ]")
POS = ["noun", "verb", "adjective", "adverb", "preposition", "conjunction", "pronoun", "determiner", "interjection",
       "numeral", "particle", "article", "phrase", "prefix", "suffix", "abbreviation", "proper noun", "contraction"]

SYSTEM = """You write the learner layer of EVE, a free English–Vietnamese dictionary for Vietnamese learners of English, \
from beginners to advanced. For each English headword you get its English Wiktionary senses (ids like n1.3) and the \
Vietnamese meanings from older Vietnamese dictionaries (ids like f0.2). These older meanings are often useful but \
sometimes garbled, attached to the wrong word, too literal, or dated.

For each headword return:

senses: the senses a learner needs, in the order a learner should see them: the most common part of speech first, \
and within it the most common sense first (how often people meet it today, not history or Wiktionary's order). \
Usually 1–4 per part of speech, more only for words with many everyday senses (set, run, get, take). Leave out \
archaic, obsolete, dialectal and rare senses and narrow technical ones unless they are the word's main use (a \
technical word's main sense is its technical one). Leave out senses that are only a proper name. Each sense:
- refs: the Wiktionary sense ids it covers, all of the same part of speech. Merge near-duplicate Wiktionary senses.
- pos: that part of speech, as written in the input.
- def: a new definition in plain English that a B1 learner understands, at most 20 words, starting with a lowercase \
letter (unless it starts with a name) and with no full stop at the end. If the sense is used only in a fixed phrase, \
start with the phrase in parentheses: "(in kind) with goods or services instead of money". Do not copy Wiktionary's \
wording or any published dictionary's.
- grammar: "" or a short code: nouns [C], [U], [C, U], [usually plural], [usually singular], [plural]; verbs [T], \
[I], [I, T], [modal], or a pattern like [+ to infinitive], [+ that], [~ sb sth]; adjectives [before noun], [not before noun].
- label: "" or a register, region or field label: informal, formal, slang, offensive, old-fashioned, literary, UK, \
US, law, medicine, computing...
- vi: the Vietnamese equivalents a good modern dictionary gives, 1–3 separated by "; ", shortest accurate words \
first. Give an explanation in parentheses only when Vietnamese has no equivalent. Reuse the given Vietnamese when it \
is right and current; fix it when it is wrong, garbled, too literal or dated.
- ex: one natural example (6–16 words) showing this sense, everyday and mostly easy words, with the headword or one \
of its inflected forms written exactly as in the sentence; and a natural Vietnamese translation of it (not word by \
word).

fvdp: for every f id given, one of: the Wiktionary sense id it translates; "none" if it is a correct meaning of \
this headword that the Wiktionary senses do not cover; "wrong" if it is garbled, belongs to a different word, or \
mistranslates. Use "wrong" only when you are sure. If only part of it is right (the text runs into another word's \
meaning, or a garbled tail), give the sense id, then " :: ", then only the right part, copied exactly from the \
given text without changing a character: "a2.1 :: tử tế, ân cần, có lòng tốt" (or "none :: …" when the right \
part is a meaning the senses do not cover).

Before answering, check every sense:
- It is how the word is used in standard English today, and the example is a sentence a careful native speaker \
would write ("Walk until the bridge" is not; "Walk until you reach the bridge" is).
- pos and grammar describe the example: "to" in "I came to help" is the infinitive marker, not a conjunction; a \
modal is [modal].
- Every Vietnamese word is a real, current word used with that meaning (not "nhạc phổ" for sheet music; "bản nhạc").
- The example translation keeps the exact meaning: "by Friday" is "chậm nhất là thứ Sáu", not "trước thứ Sáu"; \
negation, time, number and who does what stay the same; no detail is added or lost.
- The Vietnamese equivalents translate the definition, not a neighbouring sense.

Return only the JSON."""

SCHEMA = {
    "type": "object",
    "properties": {"words": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "headword": {"type": "string"},
            "senses": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "refs": {"type": "array", "items": {"type": "string"}},
                    "pos": {"type": "string"},
                    "def": {"type": "string"},
                    "grammar": {"type": "string"},
                    "label": {"type": "string"},
                    "vi": {"type": "string"},
                    "ex": {"type": "object", "properties": {"en": {"type": "string"}, "vi": {"type": "string"}},
                           "required": ["en", "vi"]},
                },
                "required": ["refs", "pos", "def", "grammar", "label", "vi", "ex"]}},
            "fvdp": {"type": "object", "additionalProperties": {"type": "string"}},
        },
        "required": ["headword", "senses", "fvdp"]}}},
    "required": ["words"],
}


def short(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def word_input(e: dict) -> tuple[dict, dict, dict]:
    """(what the model sees, sense id -> (pos, gloss), fvdp id -> vi text)."""
    senses, fv, blocks = {}, {}, []
    fi = 0
    for bi, b in enumerate(e.get("pos", []), 1):
        out = {"pos": b["pos"], "senses": []}
        if b.get("cefr"):
            out["cefr"] = b["cefr"]
        glosses, shown = {s["gloss"] for s in b["senses"]}, set()
        for si, s in enumerate(b["senses"], 1):
            sid = f"{b['pos'][0]}{bi}.{si}"
            p = s.get("parent")
            if p and p not in glosses and p not in shown and not p.rstrip().endswith(":") \
                    and not p.startswith("Terms relating to"):
                # Wiktionary sometimes has a main meaning only as the heading of its subsenses (stepmother: "a woman
                # who is a subsequent wife of a person's parent" > figurative, animal); offer it as a sense, which
                # resolves to its first subsense, where the full entry shows it
                shown.add(p)
                senses[sid + "m"] = (b["pos"], s["gloss"])
                out["senses"].append({"id": sid + "m", "gloss": short(p, 300)})
            senses[sid] = (b["pos"], s["gloss"])
            row = {"id": sid, "gloss": short(s["gloss"], 300)}
            if s.get("tags"):
                row["tags"] = s["tags"]
            ex = [x["text"] for x in s.get("examples", []) if len(x["text"]) <= 140]
            if ex:
                row["ex"] = ex[0]
            if s.get("vi"):
                row["vi"] = "; ".join(s["vi"])
            out["senses"].append(row)
        vis = []
        for g in b.get("vi", []):
            for m in g["meanings"]:
                fid = f"f{fi}"
                fi += 1
                fv[fid] = m["vi"]
                row = {"id": fid, "vi": short(m["vi"], 200), "src": g.get("source", "")}
                exs = [f"{x['en']} = {x['vi']}" for x in m.get("examples", []) if x.get("vi")][:2]
                if exs:
                    row["ex"] = exs
                vis.append(row)
        if vis:
            out["vietnamese"] = vis
        blocks.append(out)
    model = {"headword": e["headword"], "blocks": blocks}
    if e.get("cefr"):
        model["cefr"] = e["cefr"]["level"]
    return model, senses, fv


def forms_of(e: dict) -> set[str]:
    w = e["headword"]
    out = {w, w.lower()}
    for b in e.get("pos", []):
        for v in (b.get("forms") or {}).values():
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str):
                    out.add(x)
    out |= set(e.get("lookup_forms", []))
    if " " not in w:  # regular inflections the form tables leave out
        out |= {w + "s", w + "es", w + "ed", w + "d", w + "ing", w[:-1] + "ing", w[:-1] + "ies", w + w[-1] + "ed",
                w + w[-1] + "ing", w[:-1] + "ied"}
    return {x.lower() for x in out}


BE = {"be": ["be", "am", "is", "are", "was", "were", "been", "being", "'m", "'s", "'re"]}


def word_forms(w: str) -> list[str]:
    if w in BE:
        return BE[w]
    return [w, w + "s", w + "es", w + "ed", w + "d", w + "ing", w[:-1] + "ing", w[:-1] + "ies", w + w[-1] + "ed",
            w + w[-1] + "ing", w[:-1] + "ied"]


def find_word(text: str, forms: set[str], headword: str = "") -> list[int] | None:
    low = text.lower().replace("\u2019", "'")
    for f in sorted(forms, key=len, reverse=True):
        lead = "" if f.startswith("'") else r"(?<!\w)"  # clitics attach: "'m" in "I'm"
        m = re.search(lead + re.escape(f) + r"(?!\w)", low)  # "fifteen-love" counts
        if m:
            return [m.start(), m.end()]
    parts = headword.lower().split()
    if len(parts) > 1:
        # a phrase used split or inflected: "give it up", "is on", "was handed over"
        firsts = {f.split()[0] for f in forms if f.split()[1:] == parts[1:]} | set(word_forms(parts[0]))
        first = "|".join(re.escape(x) for x in sorted(firsts, key=len, reverse=True))
        rest = r"\W+".join(re.escape(x) for x in parts[1:])
        m = re.search(rf"(?<!\w)(?:{first})(?:\W+[\w'-]+){{0,3}}?\W+{rest}(?!\w)", low)
        if m:
            return [m.start(), m.end()]
    return None


def pieces(s: str) -> set[str]:
    return {x.strip() for x in re.split(r"[,;]", s) if x.strip()}


def check(ans: dict, e: dict, senses: dict, fv: dict) -> tuple[dict | None, list[str]]:
    errs, out = [], []
    forms = forms_of(e)
    for i, s in enumerate(ans.get("senses", [])):
        tag = f"sense {i + 1}"
        refs = [r for r in s.get("refs", [])]
        bad = [r for r in refs if r not in senses]
        if not refs or bad:
            errs.append(f"{tag}: unknown refs {bad or refs}")
            continue
        if any(senses[r][0] != s["pos"] for r in refs):
            errs.append(f"{tag}: refs {refs} are not all {s['pos']}")
            continue
        if len(s["def"].split()) > 26 or not s["def"].strip():
            errs.append(f"{tag}: def has {len(s['def'].split())} words")
        if not VI_LETTERS.search(s["vi"]) and not re.search(r"[A-Za-z]", s["vi"]):
            errs.append(f"{tag}: vi is empty")
        if not VI_LETTERS.search(s["ex"]["vi"]):
            errs.append(f"{tag}: example translation is not Vietnamese")
        span = find_word(s["ex"]["en"], forms, e["headword"])
        if not span:
            errs.append(f"{tag}: example does not use {e['headword']!r} or its forms")
        out.append({"refs": [senses[r][1] for r in refs], "pos": s["pos"], "def": s["def"].strip(),
                    "grammar": s["grammar"].strip(), "label": s["label"].strip(), "vi": s["vi"].strip(),
                    "ex": {"en": s["ex"]["en"].strip(), "vi": s["ex"]["vi"].strip(), "bold": [span] if span else []}})
    if not out:
        errs.append("no senses")
    fmap = {}
    for fid, v in (ans.get("fvdp") or {}).items():
        if fid not in fv:
            continue
        v = v.strip()
        if v in ("none", "wrong"):
            fmap[fv[fid]] = v
        elif v in senses:
            fmap[fv[fid]] = senses[v][1]
        elif " :: " in v:
            sid, keep = (x.strip() for x in v.split(" :: ", 1))
            if (sid in senses or sid == "none") and keep and all(x in fv[fid] for x in pieces(keep)):
                fmap[fv[fid]] = [senses[sid][1] if sid in senses else "none", keep]
            else:
                errs.append(f"fvdp {fid}: the kept part must be pieces of the given text, copied exactly")
    if errs:
        return None, errs
    return {"headword": e["headword"], "senses": out, "fvdp": fmap}, []


def call_model(words: list[dict], model: str, extra: str = "") -> list[dict]:
    prompt = ("Headwords:\n" + "\n".join(json.dumps(w, ensure_ascii=False) for w in words) + extra)
    cmd = ["claude", "-p", "--model", model, "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config",
           "--no-session-persistence", "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
    while True:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900, cwd="/tmp")
        if "usage_limit_reached" in r.stdout or "rate_limit_error" in r.stdout:
            # the subscription's usage window is spent: wait for it to reset instead of failing every batch
            print("  usage limit reached; waiting 10 min", file=sys.stderr)
            time.sleep(600)
            continue
        break
    if r.returncode:
        raise RuntimeError(r.stderr[-500:] or r.stdout[-500:])
    res = json.loads(r.stdout)
    data = res.get("structured_output") or json.loads(res.get("result") or "{}")
    return data.get("words", []), res.get("usage", {}), res.get("total_cost_usd", 0)


def load_entries(words: list[str]) -> dict:
    con = sqlite3.connect(DB)
    out = {}
    for w in words:
        row = con.execute("SELECT data FROM entries WHERE headword = ?", (w,)).fetchone()
        if row:
            out[w] = json.loads(row[0])
    return out


def run_batch(batch: list[dict], model: str, notes: dict | None = None):
    ins = {e["headword"]: word_input(e) for e in batch}
    done, stats = [], {"in": 0, "out": 0, "cost": 0.0, "failed": []}
    todo, extra = list(batch), ""
    flagged = [f"{e['headword']}: " + " ".join(notes[e["headword"]]) for e in batch if notes and e["headword"] in notes]
    if flagged:
        extra = ("\n\nA reviewer found these problems in an earlier answer for these words. Fix them (where the reviewer "
                 "is right) and keep what was good:\n" + "\n".join(flagged))
    for attempt in range(2):
        answers, usage, cost = call_model([ins[e["headword"]][0] for e in todo], model, extra)
        stats["in"] += usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0) \
            + usage.get("cache_creation_input_tokens", 0)
        stats["out"] += usage.get("output_tokens", 0)
        stats["cost"] += cost or 0
        by = {a.get("headword"): a for a in answers}
        retry, notes = [], []
        for e in todo:
            w = e["headword"]
            a = by.get(w)
            if a is None:
                retry.append(e)
                notes.append(f"{w}: missing from your answer")
                continue
            ok, errs = check(a, e, ins[w][1], ins[w][2])
            if ok:
                ok.update(model=model, prompt=PROMPT_VERSION, date=time.strftime("%Y-%m-%d"))
                done.append(ok)
            else:
                retry.append(e)
                notes.append(f"{w}: " + "; ".join(errs))
        if not retry:
            break
        todo = retry
        extra = "\n\nYour previous answer for these words failed checks; answer again and fix:\n" + "\n".join(notes)
    stats["failed"] = [e["headword"] for e in todo if e["headword"] not in {d["headword"] for d in done}]
    if stats["failed"]:
        print("  failed: " + " | ".join(notes)[:2000], file=sys.stderr)
    return done, stats


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("word")
    r = sub.add_parser("run")
    r.add_argument("words")
    r.add_argument("out")
    r.add_argument("--model", default="sonnet")
    r.add_argument("--batch", type=int, default=6)
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--notes", help="ai_review.py output: words judged wrong are asked again with the reviewer's notes")
    a = ap.parse_args()
    if a.cmd == "show":
        e = load_entries([a.word])[a.word]
        print(json.dumps(word_input(e)[0], ensure_ascii=False, indent=1))
        return
    out = Path(a.out)
    have = set()
    if out.exists():
        have = {json.loads(l)["headword"] for l in out.open(encoding="utf-8") if l.strip()}
    words = [w.strip() for w in Path(a.words).read_text().splitlines() if w.strip() and w.strip() not in have]
    notes = {}
    if a.notes:
        for x in json.loads(Path(a.notes).read_text()):
            if x["verdict"] == "wrong":
                w, n = x["id"].rsplit("#", 1)
                notes.setdefault(w, []).append(f"sense {n}: {x['issue']} Suggested: {x['fix']}")
    entries = load_entries(words)
    missing = [w for w in words if w not in entries]
    if missing:
        print(f"  not in EVE: {missing[:20]}", file=sys.stderr)
    todo = [entries[w] for w in words if w in entries]
    batches = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
    t0, tot = time.time(), {"in": 0, "out": 0, "cost": 0.0, "words": 0, "failed": []}
    with ThreadPoolExecutor(a.jobs) as pool, out.open("a", encoding="utf-8") as f:
        futs = [pool.submit(run_batch, b, a.model, notes) for b in batches]
        for n, fu in enumerate(as_completed(futs), 1):
            try:
                done, st = fu.result()
            except Exception as ex:  # one failed call must not lose the rest of the run
                print(f"  batch failed: {ex}", file=sys.stderr)
                continue
            for d in done:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
            f.flush()
            for k in ("in", "out", "cost"):
                tot[k] += st[k]
            tot["words"] += len(done)
            tot["failed"] += st["failed"]
            print(f"  {n}/{len(batches)} batches, {tot['words']} words, {tot['in']:,} in / {tot['out']:,} out tokens, "
                  f"${tot['cost']:.2f} ({time.time() - t0:.0f}s)", file=sys.stderr)
    if tot["failed"]:
        print(f"  failed checks twice: {tot['failed']}", file=sys.stderr)


if __name__ == "__main__":
    main()
