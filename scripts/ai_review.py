"""Independent review of the learner layer by a different model family (OpenAI Codex CLI).

    python scripts/ai_review.py sources/ai/learner.jsonl N OUT.json [--seed 1] [--batch 10] [--engine codex|sonnet|opus]

Samples N words and asks the reviewer to judge every learner sense: is the definition right for the word, is the
Vietnamese an accurate, natural equivalent, does the example show the sense, is its translation faithful and natural.
Prints the share of senses judged ok / minor / wrong, and every problem found, so errors can be measured (and the
prompt fixed or words regenerated) instead of guessed at.
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from pathlib import Path

PROMPT = """You are reviewing entries of an English–Vietnamese learner's dictionary written by another AI. For each \
sense below judge four things: the English definition is correct for this headword and part of speech; the \
Vietnamese equivalents are accurate and natural modern Vietnamese; the example sentence shows this sense; the \
example's Vietnamese translation is faithful and natural. Verdict per sense: "ok" (all fine), "minor" (understandable \
but could be better: slightly unnatural wording, a missing better equivalent), "wrong" (a learner would be misled: \
wrong meaning, wrong equivalent, mistranslated example). Explain every minor or wrong verdict in one sentence, in \
English, and give the fix. Be strict but fair; do not flag stylistic preferences as wrong.

Entries (id = word#sense):
"""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["reviews"],
    "properties": {"reviews": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["id", "verdict", "issue", "fix"],
        "properties": {"id": {"type": "string"}, "verdict": {"type": "string", "enum": ["ok", "minor", "wrong"]},
                       "issue": {"type": "string"}, "fix": {"type": "string"}}}}},
}


def review_claude(prompt: str, model: str) -> list[dict]:
    while True:
        r = subprocess.run(["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--no-session-persistence",
                            "--output-format", "json", "--json-schema", json.dumps(SCHEMA)],
                           input=prompt, capture_output=True, text=True, timeout=1800, cwd="/tmp")
        if "usage_limit_reached" in r.stdout or "rate_limit_error" in r.stdout:
            print("  usage limit reached; waiting 10 min", file=sys.stderr)
            time.sleep(600)
            continue
        break
    if r.returncode:
        raise RuntimeError(r.stderr[-800:] or r.stdout[-800:])
    res = json.loads(r.stdout)
    return (res.get("structured_output") or json.loads(res["result"]))["reviews"]


def review(rows: list[dict], engine: str = "codex") -> list[dict]:
    lines = []
    for r in rows:
        for i, s in enumerate(r["senses"], 1):
            lines.append(json.dumps({"id": f"{r['headword']}#{i}", "pos": s["pos"], "def": s["def"], "vi": s["vi"],
                                     "example": s["ex"]["en"], "example_vi": s["ex"]["vi"]}, ensure_ascii=False))
    if engine != "codex":
        return review_claude(PROMPT + "\n".join(lines), engine)
    with tempfile.TemporaryDirectory() as d:
        schema, out = Path(d) / "schema.json", Path(d) / "out.json"
        schema.write_text(json.dumps(SCHEMA))
        r = subprocess.run(["codex", "exec", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
                            "--output-schema", str(schema), "-o", str(out), "-"],
                           input=PROMPT + "\n".join(lines), capture_output=True, text=True, timeout=1800, cwd=d)
        if r.returncode or not out.exists():
            raise RuntimeError(r.stderr[-800:])
        return json.loads(out.read_text())["reviews"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("learner")
    ap.add_argument("n", type=int)
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--batch", type=int, default=10)
    ap.add_argument("--engine", default="codex", help="codex, or a Claude model (sonnet, opus)")
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.learner, encoding="utf-8") if l.strip()]
    random.seed(a.seed)
    sample = random.sample(rows, min(a.n, len(rows)))
    # each finished batch is kept in OUT.jsonl, so a stopped run resumes where it was
    part = Path(a.out + "l") if a.out.endswith(".json") else Path(a.out + ".jsonl")
    allrev, done = [], set()
    if part.exists():
        for l in part.open(encoding="utf-8"):
            if l.strip():
                x = json.loads(l)
                done.add(x["word"])
                allrev += x["reviews"]
    todo = [r for r in sample if r["headword"] not in done]
    chunks = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
    n = len(sample) - len(todo)
    with ThreadPoolExecutor(a.jobs) as pool, part.open("a", encoding="utf-8") as f:
        futs = {pool.submit(review, c, a.engine): c for c in chunks}
        for fu in as_completed(futs):
            c = futs[fu]
            try:
                got = fu.result()
            except Exception as ex:  # one failed call must not lose the rest; a rerun retries it
                print(f"  batch failed: {str(ex)[:200]}", file=sys.stderr)
                continue
            for r in c:
                mine = [x for x in got if x["id"].rsplit("#", 1)[0] == r["headword"]]
                f.write(json.dumps({"word": r["headword"], "reviews": mine}, ensure_ascii=False) + "\n")
            f.flush()
            allrev += got
            n += len(c)
            print(f"  {n}/{len(sample)} words reviewed", file=sys.stderr)
    Path(a.out).write_text(json.dumps(allrev, ensure_ascii=False, indent=1))
    c = Counter(x["verdict"] for x in allrev)
    tot = sum(c.values())
    print(f"{tot} senses: " + ", ".join(f"{k} {v} ({v / tot:.0%})" for k, v in c.most_common()))
    for x in allrev:
        if x["verdict"] != "ok":
            print(f"  [{x['verdict']}] {x['id']}: {x['issue']} -> {x['fix']}")


if __name__ == "__main__":
    main()
