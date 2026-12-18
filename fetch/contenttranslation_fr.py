"""Wikipedia Content Translation dump 20261204, the sections translated from French into Corsican (fr -> co),
CC BY-SA 4.0 -> corso/contenttranslation-fr. The it/en sources are in contenttranslation.py (comuni/contenttranslation),
whose raw/ dump this converter reads; the rules are the same: unedited MT and untranslated copies are dropped,
sections with the same number of sentences are aligned by count, short multi-sentence paragraphs are kept whole;
reference lists and footnote marks are dropped. All rows clean=0 (new sources enter unchecked); group =
translation id.

    python fetch/contenttranslation_fr.py <data>
"""
from collections import Counter
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write, norm

SPLIT = re.compile(r"(?<=[.!?…])\s+(?=[\"«(\[A-ZÀ-ÖØ-Þ])")


def text(r, k):
    return norm(re.sub(r"\[\s*\d+\s*\]", "", (r.get(k) or {}).get("content") or ""))


def sim(a, b):
    x, y = Counter(a.lower().split()), Counter(b.lower().split())
    return 2 * sum((x & y).values()) / max(1, sum(x.values()) + sum(y.values()))


def rows(raw):
    for r in json.load(gzip.open(raw / "cx-corpora._2_.text.json.gz")):
        if r["targetLanguage"] != "co" or r["sourceLanguage"] != "fr":
            continue
        src, tgt, mt = text(r, "source"), text(r, "target"), text(r, "mt")
        if "↑" in src + tgt:  # reference lists
            continue
        if not src or not tgt or mt and sim(mt, tgt) > 0.98 or sim(src, tgt) > 0.95:
            continue
        group = f"cx-{r['id'].split('/')[0]}"
        ss, ts = SPLIT.split(src), SPLIT.split(tgt)
        if len(ss) == len(ts) == 1:
            yield "cos", tgt, "fr", src, "", 0, group
        elif len(ss) == len(ts):
            for s, t in zip(ss, ts):
                yield "cos", t, "fr", s, "", 0, group
        elif len(tgt) <= 600:
            yield "cos", tgt, "fr", src, "", 0, group


if __name__ == "__main__":
    d = data_dir()
    out = d / "corso/contenttranslation-fr"
    out.mkdir(parents=True, exist_ok=True)
    write(out, rows(d / "comuni/contenttranslation/raw"))
