"""Parse the OVDP/FVDP English-Vietnamese StarDict (GPLv2) into structured JSONL.

Markup of the source definitions:
    @headword /ipa/          header
    *  danh từ               part of speech (Vietnamese label)
    - meaning                Vietnamese meaning
    =english example+ vietnamese translation
    !idiom                   idiom / set phrase (followed by - meanings)
    @Chuyên ngành kinh tế    specialist section (kinh tế | kỹ thuật)
    @Lĩnh vực: xây dựng      specialist sub-field
    -term                    specialist Vietnamese term
"""
from __future__ import annotations

import gzip
import json
import re
import struct
import sys
import unicodedata

from common import INTER, SOURCES, clean_space, dedupe, nfc, vi_pos_to_canon, write_jsonl
from fvdp_repair import Repairer

SRC = SOURCES / "fvdp" / "AnhViet" / "stardict_en_vi"
BAD_CHARS = set("ÌÏÐÑÖ×ØÛÜÞßæçëîïðñöøûüþÿẲẴẶẰ")  # never used in Vietnamese glosses


VI_LETTER = "[à-ãèéêìíòóôõùúýăđĩũơưạ-ỹ]"


def read_stardict(folder):
    idx = (folder / "en_vi.idx").read_bytes()
    data = gzip.open(folder / "en_vi.dict.dz").read()
    i = 0
    while i < len(idx):
        j = idx.index(b"\0", i)
        word = idx[i:j].decode("utf-8")
        off, size = struct.unpack(">II", idx[j + 1 : j + 9])
        i = j + 9
        yield word, data[off : off + size].decode("utf-8", "replace")


def looks_corrupt(s: str) -> bool:
    if "�" in s:
        return True
    if any(unicodedata.combining(c) for c in s):
        return True
    if any(c in BAD_CHARS for c in s):
        return True
    if re.search(r"[A-Za-zÀ-ỹ]\d[A-Za-zÀ-ỹ]", s):
        return True
    return False


# A later layer of the source writes field labels as abbreviations in angle brackets: "<thgt> tiệc ngọt".
TAG_VI = {
    "thgt": "thông tục", "Mỹ": "Mỹ", "y": "y học", "vt": "viết tắt", "bóng": "nghĩa bóng", "thực": "thực vật học",
    "nhạc": "âm nhạc", "thể": "thể thao", "động": "động vật học", "qsự": "quân sự", "hóa": "hoá học",
    "pháp": "pháp lý", "snh": "số nhiều", "lóng": "từ lóng", "chtrị": "chính trị", "kỹ": "kỹ thuật",
    "ngôn": "ngôn ngữ học", "phẫu": "giải phẫu", "tin": "tin học", "đùa": "đùa cợt", "tôn": "tôn giáo",
    "toán": "toán học", "lý": "vật lý", "hải": "hàng hải", "rađiô": "rađiô", "cổ": "cổ", "ktrúc": "kiến trúc",
    "thvăn": "thiên văn học", "hiếm": "hiếm", "văn": "văn học", "sử": "sử học", "sinh": "sinh học",
    "không": "hàng không", "kinh tế": "kinh tế", "skhấu": "sân khấu", "khngu": "khẩu ngữ", "kng": "khẩu ngữ",
    "khng": "khẩu ngữ", "thương": "thương mại", "triết": "triết học", "địa": "địa lý, địa chất", "in": "ngành in",
    "ngân hàng": "ngân hàng", "ngôn ngữ nhà trường": "ngôn ngữ nhà trường", "thơ": "thơ ca",
    "khoáng": "khoáng vật học", "nggiao": "ngoại giao", "khcổ": "khảo cổ học", "nghệ": "nghệ thuật",
    "điện": "điện học", "đsắt": "đường sắt", "kinh thánh": "kinh thánh", "đngữ": "định ngữ", "điện ảnh": "điện ảnh",
    "tchính": "tài chính", "tlý": "tâm lý học", "đen&bóng": "nghĩa đen & nghĩa bóng", "bài": "đánh bài",
    "nghĩa đen": "nghĩa đen", "phật": "Phật giáo", "đánh cờ": "đánh cờ", "xấu": "nghĩa xấu", "dược học": "dược học",
    "nông": "nông nghiệp", "thần thoại": "thần thoại",
}


def expand_tags(s: str) -> str:
    def run(m):
        parts = [p.strip() for t in re.findall(r"<([^<>]{1,24})>", m.group(0)) for p in t.split(",")]
        if not all(p in TAG_VI for p in parts):
            return m.group(0)  # literal angle brackets (HTML tags, "virus <=> anti-virus")
        return "(" + ", ".join(dict.fromkeys(TAG_VI[p] for p in parts)) + ") "
    s = re.sub(r"(?:<[^<>]{1,24}>\s*)+", run, s)
    return re.sub(r"\(\s*\(([^()]*)\)\s*\)", r"(\1)", s)  # "(<thgt>)" -> "((thông tục))" -> "(thông tục)"


VI_MARKS = re.compile(r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)


def clean_vi(s: str) -> str:
    s = expand_tags(clean_space(nfc(s)))
    s = re.sub(r"\(từ Mỹ,\s*nghĩa Mỹ\)", "(Mỹ)", s)
    s = re.sub(r"\(từ cổ,\s*nghĩa cổ\)", "(cổ)", s)
    s = re.sub(r"\(từ hiếm,\s*nghĩa hiếm\)", "(hiếm)", s)
    s = re.sub(r"\(địa lý,\s*d?địa chất\)", "(địa lý, địa chất)", s)
    s = re.sub(r"\(thần thoại,\s*thần học\)", "(thần thoại, thần học)", s)
    s = s.replace("(thể dục,thể thao)", "(thể thao)").replace("(th ca)", "(thơ ca)")
    s = re.sub(r"^bộm\s+(\([^()]*\)\s*)*", "", s, flags=re.I)  # stray token in the source's "abandon" entry
    # collapse repeated parentheticals: "(nhiếp ảnh) (nhiếp ảnh)"
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"(\([^()]+\))\s*\1", r"\1", s)
    s = re.sub(r"\s+([,;.])", r"\1", s)
    return s.strip(" ;,")


def norm_ipa(s: str) -> str:
    s = s.strip().strip("/[]").strip()
    s = s.replace("'", "ˈ").replace(",", "ˌ").replace(":", "ː").replace("ɳ", "ŋ")
    return f"/{s}/" if s else ""


# a Vietnamese noun phrase: "sự xén", "tính trái mùa", "(quân sự) cuộc chạm trán" (but not "(thuộc) sự tiến hoá")
NOUN_VI = re.compile(r"^(?:\((?!thuộc)[^)]*\)\s*)*(?:sự|cái|người|con|chiếc|vật|mớ|cú|tính|lòng|nỗi|cuộc|việc|điều|kẻ|những)\s")


IPA_CHAR = r"['ˈˌ:ɑɔəʃʒθðŋæɜʌɪʊɳ]"
PRON_TAIL = re.compile(r"\s*\[[^\]]*" + IPA_CHAR + r"[^\]]*\]\s*$")
COMMON: set[str] = set()   # syllables FVDP uses at least 3 times; set by main()
DAMAGED: set[str] = set()  # headwords whose article lost letters or carries the next word's article
# Articles found by hand to hold another word's meanings or only a fragment, with nothing to detect them by: the
# text is clean Vietnamese. Found by checking every lowercase FVDP article whose capitalised twin is a country.
WRONG_ARTICLE = {
    "india": "Indian's article: /'indjən/, \"người Ân-ddộ; người da đỏ\"",
    "malawi": "a Malawian, not the country: \"người Malauy\"",
    "jordan": "a fragment: \"ùi màng để đi đái đêm)\"",
}
# Vietnamese Wiktionary's copies of those articles under another spelling (its Jordan: "jordan; ùi màng để đi đái
# đêm"); dropped with them. Its Malawi ("một quốc gia của Đông Nam Phi") is its own and stays.
WRONG_COPIES = {"Jordan"}


def junk_meaning(vi: str, word: str) -> bool:
    """Meanings that carry no translation: a bare field label or dates ("(Econ) (1883-1946)"),
    the verb's forms ("(undrew, undrawn)"), or a piece of a wrapped pronunciation header
    ("footer) /'fə:st,futə/" under first-footer, "'estimeit/" under estimate)."""
    if "/" in vi and re.search(IPA_CHAR, vi) and not re.search(VI_LETTER, re.sub(r"/[^/]*(?:/|$)", "", vi)):
        return True
    rest = re.sub(r"\((?:Econ|Tech)\)|\(\d{3,4}\s*-?\s*\d{0,4}\)", "", vi)
    if not re.sub(r"[\s.;,]", "", rest):
        return True
    # the word's own forms, bare or in brackets: "(undrew, undrawn)", "(số nhiều) oz, ozs"
    m = re.fullmatch(r"(?:\(số nhiều\)\s*)?\(?([A-Za-z ,;'-]+)\)?\.?", vi.strip())
    if m:
        items = [x.strip() for x in re.split(r"[,;]", m.group(1)) if x.strip()]
        return bool(items) and all(" " not in x and x.lower().startswith(word.lower()[:3]) for x in items)
    return False


def parse_entry(word: str, text: str) -> dict | None:
    rec = {"word": nfc(word.strip()), "ipa": None, "groups": [], "idioms": [], "specialist": [], "see": []}
    group = None
    target = None  # list of meanings currently being filled
    domain = field = None
    last_meaning = None
    in_idiom = None

    def new_group(label):
        nonlocal group
        group = {"pos_vi": label, "pos": vi_pos_to_canon(label) if label else None, "meanings": []}
        rec["groups"].append(group)
        return group

    for raw in text.split("\n"):
        line = raw.strip().lstrip("﻿")
        if not line:
            continue
        tag, body = line[0], line[1:].strip()
        if tag == "@":
            if body.startswith("Chuyên ngành"):
                domain = clean_space(body.replace("Chuyên ngành", ""))
                field = None
                continue
            if body.startswith("Lĩnh vực:"):
                field = clean_space(body.split(":", 1)[1])
                continue
            # header line: "@word /ipa/"
            m = re.match(r"^(.*?)\s*(/[^/]+/|\[[^\]]+\])\s*$", body)
            if m and rec["ipa"] is None:
                rec["ipa"] = norm_ipa(m.group(2))
            continue
        if domain is not None:
            # inside a specialist section: '-term'
            if tag == "-" and body and not looks_corrupt(body):
                term = clean_vi(body)
                if term:
                    key = field or domain
                    sec = next((s for s in rec["specialist"] if s["field"] == key), None)
                    if sec is None:
                        sec = {"domain": domain, "field": key, "terms": []}
                        rec["specialist"].append(sec)
                    sec["terms"].append(term)
            continue
        if tag == "*":
            label = expand_tags(clean_space(body)).strip()  # "tính từ<Mỹ>" -> "tính từ(Mỹ)"
            label = re.sub(r"(\S)\(", r"\1 (", label)
            new_group(label)
            in_idiom = None
            continue
        if tag == "!":
            phrase = clean_space(re.sub(r"\s*\([^()]*" + VI_LETTER + r"[^()]*\)", "", body))
            if looks_corrupt(body) or re.search(VI_LETTER, phrase):
                # Vietnamese inside an English idiom: keyboard mojibake ("to go bút", "to hảden the neck") or a
                # meaning filed as an idiom ("ngừng (làm việc)" under lay). A bracketed label goes first:
                # "the man in (mỹ: on) the street", "to sign up (Mỹ)".
                in_idiom = None
                continue
            prev = rec["idioms"][-1]["phrase"] if rec["idioms"] and not rec["idioms"][-1]["meanings"] else None
            glued = [i["phrase"] for i in rec["idioms"] if phrase.startswith(i["phrase"] + " to ")]
            if prev and glued:
                # an empty cross-reference idiom glued its target onto the next one: "!to lay away" followed by
                # "!to lay aside to lay before" (to lay away = to lay aside; then "to lay before")
                phrase = phrase[len(max(glued, key=len)) + 1:]
            in_idiom = {"phrase": phrase, "meanings": []}
            rec["idioms"].append(in_idiom)
            continue
        if tag == "-" or tag == "(":
            body = line[1:].strip() if tag == "-" else line
            if PRON_TAIL.search(body):
                # A pronunciation glued onto a meaning. Usually the next part of speech's stress ("tập san
                # thời sự[di'dʤest]", digest), dropped. But after gibberish it is the lost header of the next
                # word, whose article follows: arse "nhuôi át['ɑ:sinl]" then arsenal's meanings, scholar
                # "ghuôi ỉ['skɔləli]" then scholarly's. The article ends there.
                body = PRON_TAIL.sub("", body)
                if COMMON and any(not t.isascii() and t.lower() not in COMMON for t in re.findall(r"[^\W\d_]+", body)):
                    DAMAGED.add(rec["word"])
                    break
            if not body or looks_corrupt(body):
                last_meaning = None
                continue
            m = {"vi": clean_vi(body), "examples": []}
            if not m["vi"]:
                continue
            if in_idiom is not None:
                in_idiom["meanings"].append(m)
            else:
                if group is None:
                    new_group(None)
                group["meanings"].append(m)
            last_meaning = m
            continue
        if tag == "=":
            if looks_corrupt(body) or last_meaning is None:
                continue
            en, _, vi = body.partition("+")
            if not vi.strip():  # a few lines use " : " instead of "+"
                left, sep, right = body.rpartition(" : ")
                if sep and VI_MARKS.search(right):
                    en, vi = left, right
            en = clean_space(en)
            if en and vi.strip():
                last_meaning["examples"].append({"en": en, "vi": clean_vi(vi)})
            elif len(en.split()) >= 5:  # untranslated: keep sentences, drop fragments ("t to die down", "...f")
                last_meaning["examples"].append({"en": en})
            continue
        if tag == "+" or line.startswith("Xem"):
            rec["see"].append(clean_space(line.lstrip("+ ")))
            continue
        # anything else: wrapped/corrupt fragments -> drop
    for g in rec["groups"]:
        g["meanings"] = [m for m in g["meanings"] if not junk_meaning(m["vi"], rec["word"])]
        if g["pos"] in ("verb", "adjective") and len(g["meanings"]) >= 2 and \
                sum(bool(NOUN_VI.match(m["vi"])) for m in g["meanings"]) >= 0.75 * len(g["meanings"]):
            # a noun section under a verb/adjective heading: "lowness (tính từ): sự thấp bé…",
            # "clip (ngoại động từ): sự xén, mớ lông xén ra…"
            g["pos"], g["pos_vi"] = "noun", "danh từ"
        if g["pos"] and g["pos"] != "noun":
            # "(số nhiều)" can't label a verb or adjective meaning; on these few it stands for biology,
            # wrongly expanded in the source ("arterialise: (số nhiều) biến máu tĩnh mạch…", "commensal: (số nhiều) hội sinh")
            for m in g["meanings"]:
                m["vi"] = re.sub(r"^\(số nhiều\)\s*", "", m["vi"])
        g["meanings"] = dedupe(g["meanings"], key=lambda m: m["vi"])
    rec["groups"] = [g for g in rec["groups"] if g["meanings"]]
    rec["idioms"] = [i for i in rec["idioms"] if i["meanings"]]
    for s in rec["specialist"]:
        s["terms"] = dedupe(s["terms"])
    if not (rec["groups"] or rec["idioms"] or rec["specialist"]):
        return None
    if not rec["see"]:
        del rec["see"]
    return rec


def merge(a: dict, b: dict) -> dict:
    a["ipa"] = a["ipa"] or b["ipa"]
    for k in ("groups", "idioms", "specialist", "see"):
        if b.get(k):
            a.setdefault(k, []).extend(b[k])
    return a


def main():
    out = INTER / "fvdp.jsonl.gz"
    merged: dict[str, dict] = {}
    rejected = set()
    articles = list(read_stardict(SRC))
    repairer = Repairer(articles)
    COMMON.update(t for t, c in repairer.uni.items() if c >= 3)
    for k, (w, t) in enumerate(articles):
        fixed = repairer.fix(k, t)
        if k in repairer.damaged:
            DAMAGED.add(nfc(w.strip()))
        t = fixed
        if w.startswith("00-database"):
            continue
        if w.strip() in WRONG_ARTICLE:
            DAMAGED.add(w.strip())  # Vietnamese Wiktionary's copy goes too
            DAMAGED.update(c for c in WRONG_COPIES if c.lower() == w.strip())
            continue
        if re.search(r"[^\x00-\x7f]", w):
            # An accent-adding find-and-replace in the source overwrote other entries' headwords: "@début
            # /'dekstərəs/ (dextrous)", "@château /'tʃɔ:,beikən/" (chaw-bacon), "@séance /'seksi/". The glossaries
            # add Vietnamese-keyboard mojibake ("Threshold analysí"). The ASCII twins (debut, chateau) are intact.
            rejected.add(nfc(w.strip()))
            continue
        r = parse_entry(w, t)
        if r:
            merged[r["word"]] = merge(merged[r["word"]], r) if r["word"] in merged else r
    (INTER / "fvdp_rejected.json").write_text(json.dumps(sorted(rejected), ensure_ascii=False))
    (INTER / "fvdp_damaged.json").write_text(json.dumps(sorted(DAMAGED), ensure_ascii=False))
    n = write_jsonl(out, merged.values())
    print(f"fvdp: {n} entries -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
