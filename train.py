"""Fine-tune NLLB-200 with LoRA on one variety, in both directions with each pivot, and score
the test set direction by direction.

    python train.py lij --corpus corpus --out runs        # on a GPU (Colab T4 or better)
"""
import argparse
import csv
import json
from pathlib import Path

from vernacula.nllb import DEFAULT_MODEL, attach_lora, build_dataset, finetune, load_base, score, translate


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lang")
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--out", type=Path, default=Path("runs"))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--epochs", type=int, default=2)
    a = ap.parse_args()

    train, test = (read(a.corpus / a.lang / f"{s}.tsv") for s in ("train", "test"))
    pivots = sorted({r["pivot"] for r in train})
    directions = []
    for pv in pivots:
        rows = [r for r in train if r["pivot"] == pv]
        src, ref = [r[a.lang] for r in rows], [r["ref"] for r in rows]
        directions += [(src, ref, a.lang, pv), (ref, src, pv, a.lang)]

    model, tok = load_base(a.model)
    ft = attach_lora(model)
    out = a.out / a.lang
    finetune(ft, tok, build_dataset(tok, directions), out_dir=str(out / "adapter"),
             epochs=a.epochs, save="epoch")

    results = {}
    for pv in pivots:
        rows = [r for r in test if r["pivot"] == pv]
        src, ref = [r[a.lang] for r in rows], [r["ref"] for r in rows]
        for s, t, x, y in ((a.lang, pv, src, ref), (pv, a.lang, ref, src)):
            bleu, chrf = score(translate(ft, tok, x, s, t), y)
            results[f"{s}-{t}"] = {"n": len(x), "bleu": bleu, "chrf": chrf}
            print(f"{s}->{t}  n={len(x)}  BLEU={bleu}  chrF={chrf}")
    (out / "results.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
