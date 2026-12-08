"""Fine-tune one NLLB-200 adapter on all the varieties together, so that it translates between
any two of them, Italian and English, and score every direction.

    python train_joint.py lij lmo lld scn --corpus corpus --data <data> --out runs \
        --model facebook/nllb-200-3.3B --flores ../flores200_dataset/devtest --zero-shot

Training joins, for each variety, its pairs with Italian and English (at most --cap per
direction, drawn by a fixed seed) and the direct pairs between varieties of the OLDI Seed,
whose sentences are aligned across languages; a pair is left out when either side is in the
validation or test set of its variety. A variety with no direct pairs (Ladin) is translated
into the others zero-shot.

Scores: each variety with its pivots on its own test set; on the FLORES-200 devtest, for the
varieties NLLB-200 covers, every pair of languages, and every pair of varieties both directly
and through Italian (two steps of the same model). Directions without a reference (Ladin with
the other varieties) are written to samples.tsv, 50 sentences each, for a reader to judge.
Each score goes to <out>/joint/results.json as soon as it is computed; a run cut short
resumes from its last checkpoint and skips the scores already there.
"""
import argparse
import csv
import itertools
import json
import random
from pathlib import Path

from vernacvla.nllb import LANG, DEFAULT_MODEL, attach_lora, build_dataset, finetune, load_base, score, translate

SEED = {"it": "ita", "en": "eng"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def oldi(data, lang):
    path = data / "comuni/oldi_seed/seed" / f"{SEED.get(lang, lang)}_Latn.jsonl"
    if not path.exists():
        return None
    return [json.loads(l)["text"] for l in open(path, encoding="utf-8")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("langs", nargs="+")
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("runs"))
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--cap", type=int, default=20000)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--accum", type=int, default=1)
    ap.add_argument("--eval-batch", type=int, default=32)
    ap.add_argument("--flores", type=Path)
    ap.add_argument("--zero-shot", action="store_true")
    a = ap.parse_args()
    rng = random.Random(13)

    train = {l: read(a.corpus / l / "train.tsv") for l in a.langs}
    test = {l: read(a.corpus / l / "test.tsv") for l in a.langs}
    held = {l: {r[l] for s in ("valid", "test") for r in read(a.corpus / l / f"{s}.tsv")} for l in a.langs}

    directions, count = [], {}
    for l in a.langs:
        for pv in sorted({r["pivot"] for r in train[l]}):
            rows = [r for r in train[l] if r["pivot"] == pv]
            rows = rng.sample(rows, min(a.cap, len(rows)))
            x, y = [r[l] for r in rows], [r["ref"] for r in rows]
            directions += [(x, y, l, pv), (y, x, pv, l)]
            count[f"{l}-{pv}"] = len(rows)
    seed = {l: oldi(a.data, l) for l in a.langs}
    for l1, l2 in itertools.combinations([l for l in a.langs if seed[l]], 2):
        keep = [(s, t) for s, t in zip(seed[l1], seed[l2]) if s not in held[l1] and t not in held[l2]]
        x, y = [s for s, _ in keep], [t for _, t in keep]
        directions += [(x, y, l1, l2), (y, x, l2, l1)]
        count[f"{l1}-{l2}"] = len(keep)
    print("pairs per direction:", count, "examples:", sum(len(d[0]) for d in directions))

    out = a.out / "joint"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}

    flores = {}
    if a.flores:
        for l in a.langs + ["it", "en"]:
            f = a.flores / f"{LANG[l]}.devtest"
            if f.exists():
                flores[l] = f.read_text(encoding="utf-8").splitlines()
    varieties = [l for l in a.langs if l in flores]

    def put(k, hyp, ref, n):
        bleu, chrf = score(hyp, ref)
        results[k] = {"n": n, "bleu": bleu, "chrf": chrf}
        path.write_text(json.dumps(results, indent=1))
        print(f"{k}  n={n}  BLEU={bleu}  chrF={chrf}")

    def tr(model, tok, x, s, t):
        return translate(model, tok, x, s, t, bs=a.eval_batch)

    def evaluate(model, tok, name):
        for l in a.langs:
            for pv in sorted({r["pivot"] for r in test[l]}):
                rows = [r for r in test[l] if r["pivot"] == pv]
                x, y = [r[l] for r in rows], [r["ref"] for r in rows]
                for s, t, src, ref in ((l, pv, x, y), (pv, l, y, x)):
                    k = f"{name} test {s}->{t}"
                    if k not in results:
                        put(k, tr(model, tok, src, s, t), ref, len(src))
        for s, t in itertools.permutations(flores, 2):
            if s in ("it", "en") and t in ("it", "en"):
                continue
            k = f"{name} flores {s}->{t}"
            if k not in results:
                put(k, tr(model, tok, flores[s], s, t), flores[t], len(flores[s]))
        for s, t in itertools.permutations(varieties, 2):
            k = f"{name} flores {s}->it->{t}"
            if k not in results:
                mid = tr(model, tok, flores[s], s, "it")
                put(k, tr(model, tok, mid, "it", t), flores[t], len(flores[s]))

    def samples(model, tok):
        f = out / "samples.tsv"
        if f.exists():
            return
        rows = []
        for s in a.langs:
            x = list(dict.fromkeys(r[s] for r in test[s]))[:50]
            for t in a.langs:
                if t != s and not (s in flores and t in flores):
                    rows += [(s, t, u, v) for u, v in zip(x, tr(model, tok, x, s, t))]
        with open(f, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(["src", "tgt", "text", "translation"])
            w.writerows(rows)

    model, tok = load_base(a.model)
    if a.zero_shot:
        evaluate(model, tok, "zero-shot")
    ft = attach_lora(model)
    finetune(ft, tok, build_dataset(tok, directions), out_dir=str(out / "adapter"),
             epochs=a.epochs, batch_size=a.batch, grad_accum=a.accum, save="steps", save_steps=500)
    evaluate(ft, tok, "lora")
    samples(ft, tok)


if __name__ == "__main__":
    main()
