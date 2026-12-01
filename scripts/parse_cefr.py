"""CEFR levels from CEFR-J Vocabulary Profile 1.5 (A1-B2) and Octanove C1/C2 1.0 (CC BY-SA 4.0).

Output: build/intermediate/cefr.jsonl.gz  -> {"word", "levels": {pos: level}, "level": lowest}
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict

from common import INTER, SOURCES, canon_pos, nfc, write_jsonl

ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]
FILES = [
    (SOURCES / "cefr" / "cefrj-vocabulary-profile-1.5.csv", "CEFR-J 1.5"),
    (SOURCES / "cefr" / "octanove-vocabulary-profile-c1c2-1.0.csv", "Octanove C1/C2 1.0"),
]


def main():
    table: dict[str, dict[str, str]] = defaultdict(dict)
    src: dict[str, set] = defaultdict(set)
    for path, label in FILES:
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                lvl = (row.get("CEFR") or "").strip().upper()
                if lvl not in ORDER:
                    continue
                pos = canon_pos(row.get("pos"))
                for hw in (row.get("headword") or "").split("/"):
                    hw = nfc(hw.strip())
                    if not hw:
                        continue
                    cur = table[hw].get(pos)
                    if cur is None or ORDER.index(lvl) < ORDER.index(cur):
                        table[hw][pos] = lvl
                    src[hw].add(label)
    rows = (
        {"word": w, "levels": lv, "level": min(lv.values(), key=ORDER.index), "sources": sorted(src[w])}
        for w, lv in sorted(table.items())
    )
    n = write_jsonl(INTER / "cefr.jsonl.gz", rows)
    print(f"cefr: {n:,} headwords", file=sys.stderr)


if __name__ == "__main__":
    main()
