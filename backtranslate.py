"""Back-translate monolingual text of a variety into Italian (or English) with a trained adapter,
so that train_joint.py --bt can add the synthetic pairs in the direction into the variety.

    python backtranslate.py lld --mono <data>/ladino/la-usc_valbadia_loresmt24/la-usc_valbadia_loresmt24.parquet \
        --adapter <out>/joint/adapter --data <data> --corpus corpus --out <out>/bt/lld.tsv --n 12000

The monolingual sentences are drawn by a fixed seed among those of 5 to 60 words, after
dropping duplicates, every sentence of FLORES+ and every sentence in the validation or test set
of the variety (compared as build.py does, case and punctuation ignored); a translation is kept
unless it copies its source or its length is outside half to twice that of the source. The
output has the columns of the corpus files (<lang>, ref, pivot).
"""
import argparse
import csv
import json
import random
import re
from pathlib import Path

from vernacvla.nllb import DEFAULT_MODEL, load_base, translate


def norm(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def mono(path):
    if path.suffix == ".parquet":
        import pandas as pd
        return pd.read_parquet(path)["text"].tolist()
    if path.suffix == ".jsonl":
        return [json.loads(l)["text"] for l in open(path, encoding="utf-8")]
    return path.read_text(encoding="utf-8").splitlines()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lang")
    ap.add_argument("--mono", type=Path, required=True, help=".parquet or .jsonl with a text column, or plain text")
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--model", help="base model; by default the one the adapter was trained on")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pivot", default="it")
    ap.add_argument("--n", type=int, default=12000)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--chunk", type=int, default=1000, help="sentences translated between two saves")
    a = ap.parse_args()

    held = {norm(r[a.lang]) for s in ("valid", "test")
            for r in csv.DictReader(open(a.corpus / a.lang / f"{s}.tsv", encoding="utf-8"), delimiter="\t")}
    held |= {norm(json.loads(x)["text"]) for f in (a.data / "comuni" / "flores_plus").glob("*/*.jsonl")
             for x in open(f, encoding="utf-8")}
    seen, pool = set(), []
    for t in mono(a.mono):
        t = " ".join(str(t).split())
        k = norm(t)
        if 5 <= len(t.split()) <= 60 and k not in held and k not in seen:
            seen.add(k)
            pool.append(t)
    src = random.Random(a.seed).sample(pool, min(a.n, len(pool)))
    print(f"{len(pool)} usable sentences, translating {len(src)}")

    if not a.model:
        cfg = json.loads((Path(a.adapter) / "adapter_config.json").read_text())
        a.model = cfg.get("base_model_name_or_path") or DEFAULT_MODEL
    model, tok = load_base(a.model, adapter=a.adapter)
    # translated in chunks appended to <out>.part, so that a run cut short (Colab's time
    # limit) starts again from the first sentence not yet translated
    part = a.out.with_suffix(a.out.suffix + ".part")
    part.parent.mkdir(parents=True, exist_ok=True)
    done = [r for r in csv.reader(open(part, encoding="utf-8"), delimiter="\t")] if part.exists() else []
    done = [r for r in done if len(r) == 2]  # a line cut by the disconnection is dropped
    if [r[0] for r in done] != src[:len(done)]:
        done = []  # written for another sample (other --n, --seed or text): start again
        part.unlink(missing_ok=True)
    if done:
        print(f"resuming after {len(done)} sentences")
    with open(part, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        for i in range(len(done), len(src), a.chunk):
            x = src[i:i + a.chunk]
            rows = list(zip(x, translate(model, tok, x, a.lang, a.pivot, bs=a.batch)))
            w.writerows(rows)
            f.flush()
            done += rows
            print(f"{len(done)} / {len(src)}", flush=True)
    src, hyp = [r[0] for r in done], [r[1] for r in done]
    keep = [(s, h) for s, h in zip(src, hyp)
            if norm(s) != norm(h) and 0.5 <= len(h.split()) / len(s.split()) <= 2]
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        w.writerow([a.lang, "ref", "pivot"])
        w.writerows([s, h, a.pivot] for s, h in keep)
    print(f"kept {len(keep)} of {len(src)} -> {a.out}")
    part.unlink()


if __name__ == "__main__":
    main()
