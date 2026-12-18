"""Write the parallel data of one variety as TSV files, one per split.

    python build.py lij --data ~/GDrive/traduttori-dialetti/data --out corpus

Both sides are normalised first (NFKC, and the typographic apostrophes ’ ‘ ‛ ʼ written as ', since the
NLLB-200 tokenizer reads ’ as an unknown token and drops it from its output); dictionary examples, which
start in lowercase, get a capital like the sentences of every test set. Duplicates are dropped, mined pairs
(WikiMatrix and the like) stay in training, and every pair whose variety side is in the test or validation
set, or nearly so (word trigrams, Jaccard at least 0.6), is kept out of training. Official splits are kept,
and clean pairs without one top up validation to 10% of the sentences (at most 500) and test to 15% (at most 1,000), drawn by a fixed seed and keeping each group (e.g. a comune) whole; these are replaced by the FLORES+ devtest when it is available. Pairs
with a side in FLORES+ dev or devtest, or nearly so, are dropped.
"""
import argparse
import hashlib
import csv
import json
import random
import re
import unicodedata
from pathlib import Path

from vernacvla.sources import SOURCES

APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "‛": "'", "ʼ": "'"})
DICTIONARIES = ("micura-",)   # sources whose examples start in lowercase
NEAR = 0.6                    # Jaccard of word trigrams above which two sentences count as the same


def clean(s):
    return unicodedata.normalize("NFKC", s).translate(APOSTROPHES).strip()


def capital(s):
    return s[:1].upper() + s[1:]


def norm(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def trigrams(s):
    w = norm(s).split()
    return {" ".join(w[i:i + 3]) for i in range(len(w) - 2)} if len(w) >= 3 else {norm(s)}


class Near:
    """The sentences of a held-out set, to tell whether another one is equal or nearly equal to one of them."""

    def __init__(self, texts):
        self.sets, self.index = [], {}
        for t in texts:
            g = trigrams(t)
            for x in g:
                self.index.setdefault(x, []).append(len(self.sets))
            self.sets.append(g)

    def __contains__(self, s):
        g, hits = trigrams(s), {}
        for x in g:
            for i in self.index.get(x, ()):
                hits[i] = hits.get(i, 0) + 1
        return any(n / (len(g) + len(self.sets[i]) - n) >= NEAR for i, n in hits.items())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lang")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("corpus"))
    ap.add_argument("--valid", type=int, default=500)
    ap.add_argument("--test", type=int, default=1000)
    ap.add_argument("--split-by-ref", action="store_true",
                    help="draw validation and test by the pivot sentence (an MD5 of its normalised text, so the same "
                         "Italian sentence falls in the same split in every variety) and drop training pairs whose "
                         "pivot sentence is held out; off by default, because it changes the test sets")
    a = ap.parse_args()

    seen, pairs = set(), []
    for src in SOURCES[a.lang]:
        for p in src(a.data):
            p.text, p.ref = clean(p.text), clean(p.ref)
            if p.source.startswith(DICTIONARIES) and len(p.text.split()) >= 3 and p.text[:1].islower() and p.ref[:1].islower():
                p.text, p.ref = capital(p.text), capital(p.ref)
            k = (p.text.strip(), p.pivot, p.ref.strip())
            if p.text.strip() and p.ref.strip() and k not in seen:
                seen.add(k)
                pairs.append(p)

    # FLORES+ dev and devtest (every variety, Italian and English) never enter the data: they are the benchmark
    flores = Near(clean(json.loads(x)["text"]) for f in (a.data / "comuni" / "flores_plus").glob("*/*.jsonl") for x in open(f, encoding="utf-8"))
    n = len(pairs)
    pairs = [p for p in pairs if p.text not in flores and p.ref not in flores]
    if n > len(pairs):
        print(f"{a.lang}: {n - len(pairs)} pairs dropped, in FLORES+")

    # official splits are kept; a draw by fixed seed among the clean pairs without one tops up
    # validation and test to their size, holding out a whole group (a comune, a chapter) or a sentence
    have = {sp: len({p.text for p in pairs if p.split == sp}) for sp in ("valid", "test")}
    taken = {p.text for p in pairs if p.split != "train"}
    free = [p for p in pairs if p.split == "train" and p.text not in taken]
    n = len({p.text for p in free if p.clean}) + sum(have.values())
    nv = max(0, min(a.valid, n // 10) - have["valid"])
    nt = max(0, min(a.test, n * 3 // 20) - have["test"])
    # a group is held out whole if it is small next to the validation set (a comune, an article), and
    # split into sentences if larger (a book of the Bible) or if there are fewer than 20 groups
    gsize = {}
    for p in free:
        if p.clean and p.group:
            gsize.setdefault(p.group, set()).add(p.text)
    whole = {g for g, t in gsize.items() if len(t) <= max(nv // 2, 1)} if len(gsize) >= 20 else set()
    unit = lambda p: "g:" + p.group if p.group in whole else "t:" + p.text
    if a.split_by_ref:
        unit = lambda p: "r:" + norm(p.ref)
    size = {}
    for p in free:
        if p.clean:
            size.setdefault(unit(p), set()).add(p.text)
    size = {u: len(t) for u, t in size.items()}
    units = sorted(size)
    if a.split_by_ref:
        units.sort(key=lambda u: hashlib.md5(u.encode("utf-8")).hexdigest())
    else:
        random.Random(13).shuffle(units)
    held, got = {}, 0
    for u in units:
        if got >= nv + nt:
            break
        held[u] = "valid" if got < nv else "test"
        got += size[u]
    for p in free:
        if p.clean:
            p.split = held.get(unit(p), "train")
    near = Near(p.text for p in pairs if p.split != "train")   # case and punctuation ignored, as for FLORES+
    n = len(pairs)
    pairs = [p for p in pairs if p.split != "train" or p.text not in near]
    if a.split_by_ref:   # the pivot side too: a held-out Italian sentence must not be a training target
        refs = {norm(p.ref) for p in pairs if p.split != "train"}
        m = len(pairs)
        pairs = [p for p in pairs if p.split != "train" or norm(p.ref) not in refs]
        print(f"{a.lang}: {m - len(pairs)} training pairs dropped, their pivot sentence is held out")
    print(f"{a.lang}: {n - len(pairs)} training pairs dropped, equal or nearly equal to validation or test")

    out = a.out / a.lang
    out.mkdir(parents=True, exist_ok=True)
    for split in ("train", "valid", "test"):
        rows = [p for p in pairs if p.split == split]
        with open(out / f"{split}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            w.writerow([a.lang, "pivot", "ref", "source", "license"])
            for p in rows:
                w.writerow([p.text, p.pivot, p.ref, p.source, p.license])
        by = {}
        for p in rows:
            by[p.pivot] = by.get(p.pivot, 0) + 1
        print(f"{a.lang} {split}: {len(rows)} pairs {by}")


if __name__ == "__main__":
    main()
