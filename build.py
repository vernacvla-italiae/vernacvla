"""Write the parallel data of one variety as TSV files, one per split.

    python build.py lij --data ~/GDrive/traduttori-dialetti/data --out corpus

Duplicates are dropped, mined pairs (WikiMatrix and the like) stay in training, and every pair whose variety side is in the test or validation set is
kept out of training. Sources without their own splits give 10% of the sentences (at most 500) to
validation and 15% (at most 1,000) to test, drawn by a fixed seed; these are replaced by the FLORES+ devtest when it is available.
"""
import argparse
import csv
import random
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

    if not any(p.split != "train" for p in pairs):
        texts = sorted({p.text for p in pairs if p.clean} or {p.text for p in pairs})
        random.Random(13).shuffle(texts)
        nv, nt = min(a.valid, len(texts) // 10), min(a.test, len(texts) * 3 // 20)
        held = {t: "valid" for t in texts[:nv]} | {t: "test" for t in texts[nv:nv + nt]}
        for p in pairs:
            p.split = held.get(p.text, "train")
    else:
        held = {p.text for p in pairs if p.split != "train"}
        pairs = [p for p in pairs if p.split != "train" or p.text not in held]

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
