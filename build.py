"""Write the parallel data of one variety as TSV files, one per split.

    python build.py lij --data ~/GDrive/traduttori-dialetti/data --out corpus

Duplicates are dropped, mined pairs (WikiMatrix and the like) stay in training, and every pair whose variety side is in the test or validation set is
kept out of training. Official splits are kept, and clean pairs without one top up validation to 10% of the sentences (at most
500) and test to 15% (at most 1,000), drawn by a fixed seed and keeping each group (e.g. a comune) whole; these are replaced by the FLORES+ devtest when it is available. Pairs
with a side in FLORES+ dev or devtest are dropped.
"""
import argparse
import csv
import json
import random
import re
from pathlib import Path

from vernacvla.sources import SOURCES


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lang")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("corpus"))
    ap.add_argument("--valid", type=int, default=500)
    ap.add_argument("--test", type=int, default=1000)
    a = ap.parse_args()

    seen, pairs = set(), []
    for src in SOURCES[a.lang]:
        for p in src(a.data):
            k = (p.text.strip(), p.pivot, p.ref.strip())
            if p.text.strip() and p.ref.strip() and k not in seen:
                seen.add(k)
                pairs.append(p)

    # FLORES+ dev and devtest (every variety, Italian and English) never enter the data: they are the benchmark
    norm = lambda s: re.sub(r"\W+", " ", s.lower()).strip()
    flores = {norm(json.loads(x)["text"]) for f in (a.data / "comuni" / "flores_plus").glob("*/*.jsonl") for x in open(f, encoding="utf-8")}
    n = len(pairs)
    pairs = [p for p in pairs if norm(p.text) not in flores and norm(p.ref) not in flores]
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
    size = {}
    for p in free:
        if p.clean:
            size.setdefault(unit(p), set()).add(p.text)
    size = {u: len(t) for u, t in size.items()}
    units = sorted(size)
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
    texts = {norm(p.text) for p in pairs if p.split != "train"}   # case and punctuation ignored, as for FLORES+
    pairs = [p for p in pairs if p.split != "train" or norm(p.text) not in texts]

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
