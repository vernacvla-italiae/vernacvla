"""Fine-tune NLLB-200 with LoRA on one variety, in both directions with each pivot, and score
the test set direction by direction.

    python train.py lij --corpus corpus --out runs        # on a GPU (Colab T4 or better)

With --flores <dir of the FLORES-200 devtest files> the variety is also scored on FLORES-200,
when NLLB-200 covers it, and --zero-shot scores the base model first, for comparison. Each
score is saved in <out>/<lang>/results.json as soon as it is computed, and a run cut short
resumes from its last checkpoint.
"""
import argparse
import csv
import json
from pathlib import Path

from vernacvla.nllb import LANG, DEFAULT_MODEL, attach_lora, build_dataset, finetune, load_base, score, translate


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
    ap.add_argument("--flores", type=Path)
    ap.add_argument("--zero-shot", action="store_true")
    a = ap.parse_args()

    train, test = (read(a.corpus / a.lang / f"{s}.tsv") for s in ("train", "test"))
    pivots = sorted({r["pivot"] for r in train})
    directions = []
    for pv in pivots:
        rows = [r for r in train if r["pivot"] == pv]
        src, ref = [r[a.lang] for r in rows], [r["ref"] for r in rows]
        directions += [(src, ref, a.lang, pv), (ref, src, pv, a.lang)]

    out = a.out / a.lang
    out.mkdir(parents=True, exist_ok=True)
    path = out / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    sets = {}
    for pv in pivots:
        rows = [r for r in test if r["pivot"] == pv]
        sets[f"test {pv}"] = ([r[a.lang] for r in rows], [r["ref"] for r in rows], pv)
    if a.flores and (a.flores / f"{LANG[a.lang]}.devtest").exists():
        x = (a.flores / f"{LANG[a.lang]}.devtest").read_text(encoding="utf-8").splitlines()
        for pv in pivots:
            y = (a.flores / f"{LANG[pv]}.devtest").read_text(encoding="utf-8").splitlines()
            sets[f"flores {pv}"] = (x, y, pv)

    def evaluate(model, tok, name):
        for key, (x, y, pv) in sets.items():
            for s_, t_, src, ref in ((a.lang, pv, x, y), (pv, a.lang, y, x)):
                k = f"{name} {key.split()[0]} {s_}->{t_}"
                if k in results:
                    continue
                bleu, chrf = score(translate(model, tok, src, s_, t_), ref)
                results[k] = {"n": len(src), "bleu": bleu, "chrf": chrf}
                path.write_text(json.dumps(results, indent=1))
                print(f"{k}  n={len(src)}  BLEU={bleu}  chrF={chrf}")

    model, tok = load_base(a.model)
    if a.zero_shot:
        evaluate(model, tok, "zero-shot")
    ft = attach_lora(model)
    finetune(ft, tok, build_dataset(tok, directions), out_dir=str(out / "adapter"),
             epochs=a.epochs, save="epoch")
    evaluate(ft, tok, "lora")


if __name__ == "__main__":
    main()
