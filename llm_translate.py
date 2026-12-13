"""Translate sentences of the varieties into Italian with a large language model, for back-translation.

    python llm_translate.py nap pms eml cos lij --probe --engine vllm --model utter-project/EuroLLM-9B-Instruct \
        --data <data> --corpus corpus --out <out>/llm/probe/EuroLLM-9B-Instruct
    python llm_translate.py nap pms --engine vllm --model ... --data <data> --corpus corpus --out <out>/llm/bt/<model> --n 10000

With --probe, the sentences are those of the test set of each variety with an Italian reference (at
most --n, drawn by a fixed seed), and the scores go to <out>/<lang>.json; with --engine nllb and
--adapter the same sentences are translated by our adapter, so that the two can be compared. Without
--probe, the sentences come from the Wikipedia of the variety (wikimedia/wikipedia on Hugging Face,
or --mono): those of 5 to 60 words, without markup, without duplicates (names and numbers ignored, so that one stub of each shape is left), and not equal or nearly equal to a sentence of
FLORES+ or of the validation or test set of any variety; the output, <out>/<lang>.tsv, has the
columns of backtranslate.py (<lang>, ref, pivot), so that train_joint.py --bt reads it. Only the
variety side is real: the model writes the Italian, which is what such models do best.

The model sees --shots pairs of the training set of the variety as examples, the same for every
sentence, and decodes greedily; a translation is kept unless it copies its source or its length is
outside half to twice that of the source.
"""
import argparse
import csv
import json
import random
import re
from pathlib import Path

from build import Near, clean, norm
from vernacvla.varieties import VARIETIES

WIKI = {"nap": "nap", "pms": "pms", "eml": "eml", "cos": "co", "lij": "lij", "scn": "scn", "vec": "vec",
        "lmo": "lmo", "fur": "fur", "srd": "sc", "lld": "lld"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL))


def wikipedia(lang, mono=None):
    if mono:
        p = Path(mono)
        if p.suffix == ".parquet":
            import pandas as pd
            texts = pd.read_parquet(p)["text"].tolist()
        elif p.suffix == ".jsonl":
            texts = [json.loads(l)["text"] for l in open(p, encoding="utf-8")]
        else:
            texts = p.read_text(encoding="utf-8").splitlines()
    else:
        from datasets import load_dataset
        texts = load_dataset("wikimedia/wikipedia", f"20231101.{WIKI[lang]}", split="train")["text"]
    for t in texts:
        for line in t.split("\n"):
            yield from re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý«\"])", line.strip())


MARKUP = re.compile(r"==|https?:|www\.|\w+:\w|[|*{}\[\]<>#]")   # headings, links, categories, tables left in the text


def prompt(lang, pivot, shots, s):
    name, pname = VARIETIES[lang][0], VARIETIES[pivot][0]
    ex = "\n".join(f"{name}: {x}\n{pname}: {y}" for x, y in shots)
    return (f"{name} is a language variety of Italy. Here are some sentences in {name} with their {pname} translation.\n\n"
            f"{ex}\n\nTranslate the following sentence from {name} into {pname}. Answer with the translation only.\n\n"
            f"{name}: {s}\n{pname}:")


def tidy(h):
    h = h.strip().split("\n")[0].strip()
    return h.strip('"“”«»').strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("langs", nargs="+")
    ap.add_argument("--engine", choices=("vllm", "nllb"), default="vllm")
    ap.add_argument("--model", help="Hugging Face id of the language model (vllm) or of NLLB (nllb)")
    ap.add_argument("--quantization", help="vLLM quantization, e.g. fp8, for a model too big for the GPU in bf16 (Gemma 3 12B on an L4)")
    ap.add_argument("--adapter", help="with --engine nllb: our adapter")
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--out", type=Path, required=True, help="folder of the outputs, one file per variety")
    ap.add_argument("--probe", action="store_true", help="translate the test set and score it")
    ap.add_argument("--mono", help="with one variety: a .parquet or .jsonl (text) or text file instead of its Wikipedia")
    ap.add_argument("--pivot", default="it")
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--shots", type=int, default=8)
    ap.add_argument("--seed", type=int, default=13)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    a.out.mkdir(parents=True, exist_ok=True)

    # sentences to translate, per variety
    jobs = {}
    held = None
    for l in a.langs:
        if a.probe:
            rows = [r for r in read(a.corpus / l / "test.tsv") if r["pivot"] == a.pivot]
            rows = rng.sample(rows, min(a.n, len(rows)))
            jobs[l] = ([r[l] for r in rows], [r["ref"] for r in rows])
            continue
        if held is None:
            held = Near([clean(json.loads(x)["text"]) for f in (a.data / "comuni" / "flores_plus").glob("*/*.jsonl")
                         for x in open(f, encoding="utf-8")]
                        + [r[v] for v in a.langs for s in ("valid", "test") for r in read(a.corpus / v / f"{s}.tsv")])
        seen, pool = set(), []
        for t in wikipedia(l, a.mono):
            t = clean(" ".join(t.split()))
            # the stubs of comuni and years differ only in names and numbers: one of each shape
            k = norm(" ".join(w for w in re.sub(r"\d+", "0", t).split() if not w[:1].isupper()))
            if 5 <= len(t.split()) <= 60 and not MARKUP.search(t) and k not in seen and t not in held:
                seen.add(k)
                pool.append(t)
        jobs[l] = (rng.sample(pool, min(a.n, len(pool))), None)
        print(f"{l}: {len(pool)} usable sentences, translating {len(jobs[l][0])}")

    if a.engine == "nllb":
        from vernacvla.nllb import DEFAULT_MODEL, load_base, translate
        model, tok = load_base(a.model or DEFAULT_MODEL, adapter=a.adapter)
        run = lambda l, src: translate(model, tok, src, l, a.pivot, bs=32)
    else:
        from vllm import LLM, SamplingParams
        llm = LLM(model=a.model, max_model_len=4096, gpu_memory_utilization=0.9, enable_prefix_caching=True,
                  quantization=a.quantization)
        params = SamplingParams(temperature=0, max_tokens=256)
        extra = {"chat_template_kwargs": {"enable_thinking": False}} if "Qwen3" in a.model else {}

        def run(l, src):
            train = [r for r in read(a.corpus / l / "train.tsv") if r["pivot"] == a.pivot and 5 <= len(r[l].split()) <= 30]
            shots = [(r[l], r["ref"]) for r in random.Random(a.seed).sample(train, min(a.shots, len(train)))]
            outs = llm.chat([[{"role": "user", "content": prompt(l, a.pivot, shots, s)}] for s in src], params, **extra)
            return [tidy(o.outputs[0].text) for o in outs]

    for l, (src, ref) in jobs.items():
        hyp = run(l, src)
        if a.probe:
            from sacrebleu.metrics import BLEU, CHRF
            res = {"n": len(hyp), "bleu": round(BLEU().corpus_score(hyp, [ref]).score, 2),
                   "chrf++": round(CHRF(word_order=2).corpus_score(hyp, [ref]).score, 2)}
            (a.out / f"{l}.json").write_text(json.dumps(res, indent=1))
            (a.out / f"{l}.txt").write_text("\n".join(hyp) + "\n", encoding="utf-8")
            print(f"{l}->{a.pivot}  {res}")
            continue
        keep = [(s, h) for s, h in zip(src, hyp) if h and norm(s) != norm(h) and 0.5 <= len(h.split()) / len(s.split()) <= 2]
        with open(a.out / f"{l}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            w.writerow([l, "ref", "pivot"])
            w.writerows([s, h, a.pivot] for s, h in keep)
        print(f"{l}: kept {len(keep)} of {len(src)}")


if __name__ == "__main__":
    main()
