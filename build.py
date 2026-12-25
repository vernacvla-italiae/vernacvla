"""Write the parallel data of one variety as TSV files, one per split.

    python build.py lij --data ~/GDrive/traduttori-dialetti/data --out corpus

Both sides are normalised first (NFKC, and the typographic apostrophes ’ ‘ ‛ ʼ written as ', since the
NLLB-200 tokenizer reads ’ as an unknown token and drops it from its output); dictionary examples, which
start in lowercase, get a capital like the sentences of every test set. Duplicates are dropped, mined pairs
(WikiMatrix and the like) stay in training, and every pair whose variety side is in the test or validation
set, or nearly so (word trigrams, Jaccard at least 0.6), is kept out of training. Official splits are kept,
and clean pairs without one top up validation to 10% of the sentences (at most 500) and test to 15% (at most 1,000), drawn by a fixed seed and keeping each group (e.g. a comune) whole; these are replaced by the FLORES+ devtest when it is available. Pairs
with a side in FLORES+ dev or devtest, or nearly so, are dropped.

With --frozen <folder>, validation and test are those stored in <folder>/<lang>/ (valid.tsv, test.tsv), so that
they stay the same when the sources change: every pair equal to one of their rows, or with its variety side nearly
equal to one of their sentences, or with its pivot sentence among theirs, is kept out of training, and so are the
official validation and test pairs of sources added since (a new test set goes beside the frozen ones, never
into them). When the folder has no files for the variety, they are drawn as above and stored there.  The pivot
sentences held out in other varieties are dropped by train_joint.py, which sees all of them (held_pivots()).
"""
import argparse
import hashlib
import csv
import json
import random
import re
import unicodedata
from pathlib import Path

from vernacvla.sources import SOURCES, Pair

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


def held_pivots(corpus, extra=()):
    """The pivot sentences (normalised as norm() does) of the validation and test sets of every variety written
    under corpus, and those of extra (e.g. the FLORES-200 devtest scored), so that no variety trains on a pivot
    sentence that another one holds out."""
    out = {norm(x) for x in extra}
    for f in sorted(Path(corpus).glob("*/valid.tsv")) + sorted(Path(corpus).glob("*/test.tsv")):
        with open(f, encoding="utf-8") as fh:
            out |= {norm(r["ref"]) for r in csv.DictReader(fh, delimiter="\t")}
    out.discard("")
    return out


def drop_held(train, held):
    """The training rows of each variety, {lang: rows}, without those whose pivot sentence (column ref) is in
    held, and the number dropped for each variety."""
    kept = {l: [r for r in rows if norm(r["ref"]) not in held] for l, rows in train.items()}
    return kept, {l: len(train[l]) - len(kept[l]) for l in train if len(train[l]) > len(kept[l])}


def collect(lang, data):
    """The pairs of every source of the variety, cleaned, without duplicates and without FLORES+."""
    seen, pairs = set(), []
    for src in SOURCES[lang]:
        for p in src(data):
            p.text, p.ref = clean(p.text), clean(p.ref)
            if p.source.startswith(DICTIONARIES) and len(p.text.split()) >= 3 and p.text[:1].islower() and p.ref[:1].islower():
                p.text, p.ref = capital(p.text), capital(p.ref)
            k = (p.text.strip(), p.pivot, p.ref.strip())
            if p.text.strip() and p.ref.strip() and k not in seen:
                seen.add(k)
                pairs.append(p)

    # FLORES+ dev and devtest (every variety, Italian and English) never enter the data: they are the benchmark
    flores = Near(clean(json.loads(x)["text"]) for f in (data / "comuni" / "flores_plus").glob("*/*.jsonl") for x in open(f, encoding="utf-8"))
    n = len(pairs)
    pairs = [p for p in pairs if p.text not in flores and p.ref not in flores]
    if n > len(pairs):
        print(f"{lang}: {n - len(pairs)} pairs dropped, in FLORES+")
    return pairs


def draw(pairs, valid=500, test=1000, by_ref=False):
    """Official splits are kept; a draw by fixed seed among the clean pairs without one tops up validation and
    test to their size, holding out a whole group (a comune, a chapter) or a sentence (by_ref: a pivot sentence)."""
    have = {sp: len({p.text for p in pairs if p.split == sp}) for sp in ("valid", "test")}
    taken = {p.text for p in pairs if p.split != "train"}
    free = [p for p in pairs if p.split == "train" and p.text not in taken]
    n = len({p.text for p in free if p.clean}) + sum(have.values())
    nv = max(0, min(valid, n // 10) - have["valid"])
    nt = max(0, min(test, n * 3 // 20) - have["test"])
    # a group is held out whole if it is small next to the validation set (a comune, an article), and
    # split into sentences if larger (a book of the Bible) or if there are fewer than 20 groups
    gsize = {}
    for p in free:
        if p.clean and p.group:
            gsize.setdefault(p.group, set()).add(p.text)
    whole = {g for g, t in gsize.items() if len(t) <= max(nv // 2, 1)} if len(gsize) >= 20 else set()
    unit = lambda p: "g:" + p.group if p.group in whole else "t:" + p.text
    if by_ref:
        unit = lambda p: "r:" + norm(p.ref)
    size = {}
    for p in free:
        if p.clean:
            size.setdefault(unit(p), set()).add(p.text)
    size = {u: len(t) for u, t in size.items()}
    units = sorted(size)
    if by_ref:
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
    return pairs


def freeze(lang, pairs, held):
    """Validation and test are the rows of held, {"valid": [...], "test": [...]}, each (text, pivot, ref, source,
    license): the pairs equal to one of them are dropped, as are the official validation and test pairs of the
    sources (they are not in the frozen sets); the rest is training, and the frozen rows are appended as they are."""
    rows = {x[:3] for v in held.values() for x in v}
    n = len(pairs)
    pairs = [p for p in pairs if p.split == "train" and (p.text, p.pivot, p.ref) not in rows]
    print(f"{lang}: {n - len(pairs)} pairs of the sources are frozen rows or official held-out pairs")
    for sp, v in held.items():
        pairs += [Pair(lang, t, pv, r, src, lic, split=sp) for t, pv, r, src, lic in v]
    return pairs


def hold_out(lang, pairs, by_ref):
    """Training pairs whose variety side is equal or nearly equal to a held-out one are dropped and, by_ref, those
    whose pivot sentence is held out."""
    near = Near(p.text for p in pairs if p.split != "train")   # case and punctuation ignored, as for FLORES+
    n = len(pairs)
    pairs = [p for p in pairs if p.split != "train" or p.text not in near]
    if by_ref:   # the pivot side too: a held-out Italian sentence must not be a training target
        refs = {norm(p.ref) for p in pairs if p.split != "train"}
        m = len(pairs)
        pairs = [p for p in pairs if p.split != "train" or norm(p.ref) not in refs]
        print(f"{lang}: {m - len(pairs)} training pairs dropped, their pivot sentence is held out")
    print(f"{lang}: {n - len(pairs)} training pairs dropped, equal or nearly equal to validation or test")
    return pairs


def read_split(path):
    with open(path, encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t")
        next(r)
        return [tuple(x) for x in r]


def write(out, lang, pairs, splits=("train", "valid", "test")):
    out.mkdir(parents=True, exist_ok=True)
    for split in splits:
        rows = [p for p in pairs if p.split == split]
        with open(out / f"{split}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            w.writerow([lang, "pivot", "ref", "source", "license"])
            for p in rows:
                w.writerow([p.text, p.pivot, p.ref, p.source, p.license])
        by = {}
        for p in rows:
            by[p.pivot] = by.get(p.pivot, 0) + 1
        print(f"{lang} {split}: {len(rows)} pairs {by}")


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
    ap.add_argument("--frozen", type=Path, metavar="FOLDER",
                    help="take validation and test from FOLDER/<lang>/ (stored there by the first run that finds "
                         "none), so that they do not change when the sources do")
    a = ap.parse_args()

    pairs = collect(a.lang, a.data)
    stored = a.frozen / a.lang if a.frozen else None
    if stored and (stored / "test.tsv").exists():
        pairs = freeze(a.lang, pairs, {sp: read_split(stored / f"{sp}.tsv") for sp in ("valid", "test")})
    else:
        pairs = draw(pairs, a.valid, a.test, a.split_by_ref)
    pairs = hold_out(a.lang, pairs, a.split_by_ref or bool(stored))
    if stored and not (stored / "test.tsv").exists():
        write(stored, a.lang, pairs, ("valid", "test"))
    write(a.out / a.lang, a.lang, pairs)


if __name__ == "__main__":
    main()
