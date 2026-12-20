"""Translate training sentences with the base model, without adapter, so that train_joint.py
--replay can mix its translations into the fine-tune and the adapter does not forget the
directions that NLLB-200 already covers.

    python replay.py fur lij lmo scn --corpus corpus --out <out>/replay --n 3000

Only the varieties that have their own token in NLLB-200 are translated (for the others the base
model has nothing to remember). For each variety and pivot, n sentences of the training set are
drawn on each side by a fixed seed and translated in both directions; a translation is kept
unless it copies its source or its length is outside half to twice that of the source. The
output, <out>/<lang>.tsv, has the columns src_lang, tgt_lang, src, tgt.
"""
import argparse
import csv
import random
import re
from pathlib import Path

from vernacvla.nllb import DEFAULT_MODEL, load_base, translate
from vernacvla.varieties import LANG, NEW


def norm(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("langs", nargs="+")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=3000, help="sentences per direction")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--pivots-from", action="append", default=[], metavar="LANG=OTHER",
                    help="a variety with no training set of its own takes the Italian and English sentences of OTHER, "
                         "translated into LANG only (oci=oci_alp: the Languedocien of FLORES, kept by the base model)")
    a = ap.parse_args()

    langs = [l for l in a.langs if LANG[l] not in NEW]
    if set(a.langs) - set(langs):
        print("skipped, not in NLLB-200:", sorted(set(a.langs) - set(langs)))
    model, tok = load_base(a.model)
    a.out.mkdir(parents=True, exist_ok=True)
    borrow = dict(x.split("=") for x in a.pivots_from)
    for l in langs:
        if l in borrow:
            rows = list(csv.DictReader(open(a.corpus / borrow[l] / "train.tsv", encoding="utf-8"), delimiter="\t"))
            out = []
            for pv in sorted({r["pivot"] for r in rows}):
                src = list(dict.fromkeys(r["ref"] for r in rows if r["pivot"] == pv and 5 <= len(r["ref"].split()) <= 60))
                src = random.Random(a.seed).sample(src, min(a.n, len(src)))
                hyp = translate(model, tok, src, pv, l, bs=a.batch)
                keep = [(x, h) for x, h in zip(src, hyp) if norm(x) != norm(h) and 0.5 <= len(h.split()) / len(x.split()) <= 2]
                out += [(pv, l, x, h) for x, h in keep] + [(l, pv, h, x) for x, h in keep]
                print(f"{l} {pv}->{l} (sentences of {borrow[l]}): kept {len(keep)} of {len(src)}")
            with open(a.out / f"{l}.tsv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
                w.writerow(["src_lang", "tgt_lang", "src", "tgt"])
                w.writerows(out)
            continue
        if not (a.corpus / l / "train.tsv").exists():
            print(f"{l}: no training set, skipped")
            continue
        rows = list(csv.DictReader(open(a.corpus / l / "train.tsv", encoding="utf-8"), delimiter="\t"))
        out = []
        for pv in sorted({r["pivot"] for r in rows}):
            pr = [r for r in rows if r["pivot"] == pv]
            for s, t, col in ((l, pv, l), (pv, l, "ref")):
                src = list(dict.fromkeys(r[col] for r in pr if 5 <= len(r[col].split()) <= 60))
                src = random.Random(a.seed).sample(src, min(a.n, len(src)))
                hyp = translate(model, tok, src, s, t, bs=a.batch)
                keep = [(x, h) for x, h in zip(src, hyp)
                        if norm(x) != norm(h) and 0.5 <= len(h.split()) / len(x.split()) <= 2]
                out += [(s, t, x, h) for x, h in keep]
                print(f"{l} {s}->{t}: kept {len(keep)} of {len(src)}")
        with open(a.out / f"{l}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            w.writerow(["src_lang", "tgt_lang", "src", "tgt"])
            w.writerows(out)


if __name__ == "__main__":
    main()
