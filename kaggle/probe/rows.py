"""The rows of a probe run in the format of reports/scaling/runs.csv, plus corpus_commit, fraction and seed.

    python kaggle/probe/rows.py --run-dir <out>/probe-f0.5 --corpus <corpus> --flores-plus <flores_plus/devtest> \
        --fraction 0.5 --seed 13 --corpus-commit f9c4eea --out probe-runs.csv [--zs-dir <run with zero-shot>]

chrF++ is recomputed from the saved translations (sacreBLEU, word order 2), the standard error by 100 bootstrap
samples of the sentences. FLORES is the text of FLORES+ on both sides (the probe translates the FLORES+ devtest, and
scores it against FLORES+): the rows keep the names of reports/scaling/build.py, where "flores200-devtest" are the
directions of the FLORES-200 languages in that text, with the same test_id as the rows of the study.
"""
import argparse
import csv
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from build import drop_held, held_pivots, norm  # noqa: E402

FLORES = {"scn": "scn_Latn", "lij": "lij_Latn", "lmo": "lmo_Latn", "vec": "vec_Latn", "fur": "fur_Latn",
          "srd": "srd_Latn", "oci": "oci_Latn", "it": "ita_Latn", "en": "eng_Latn"}
FLORES_PLUS = {"lmo_east": "lmo_Latn_east2276", "lld_gard": "lld_Latn_gard1241", "lld_badia": "lld_Latn"}
COLS = ["run", "date", "model", "lora", "cap", "steps", "variety", "direction", "test_set", "test_id", "n",
        "train_pairs", "chrfpp", "chrf", "bleu", "zero_shot_chrfpp", "se", "verified", "source", "pivot_in_train",
        "corpus_commit", "fraction", "seed"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def lines(path):
    t = path.read_text(encoding="utf-8")
    return (t[:-1] if t.endswith("\n") else t).split("\n")


def sha(src, ref):
    return hashlib.sha1("\n".join(a + "\t" + b for a, b in zip(src, ref)).encode()).hexdigest()[:10]


def hypfile(d, key):
    return d / "hyp" / (key.replace(" ", "_").replace(">", "") + ".txt")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--zs-dir", type=Path, help="run folder with the zero-shot scores (default: --run-dir)")
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--flores-plus", type=Path, required=True)
    ap.add_argument("--pivots", nargs="+", default=["it", "en"])
    ap.add_argument("--fraction", type=float, required=True)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--cap", type=int, default=24000)
    ap.add_argument("--corpus-commit", required=True)
    ap.add_argument("--model", default="NLLB-200 600M distilled")
    ap.add_argument("--lora", default="r64 attn+ffn")
    ap.add_argument("--test-set", default="own@joint2")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    import numpy as np
    from sacrebleu.metrics import CHRF
    m = CHRF(word_order=2)

    def stats(hyp, ref):
        return np.array(list(m._extract_corpus_statistics(hyp, [ref])), dtype=float)

    def chrf(st):
        return round(m._compute_score_from_stats(list(st.sum(axis=0))).score, 2)

    def se(st):
        rng = np.random.default_rng(0)
        return round(float(np.std([chrf(st[rng.integers(0, len(st), len(st))]) for _ in range(100)])), 2)

    d, zd = a.run_dir, a.zs_dir or a.run_dir
    res = json.loads((d / "results.json").read_text())
    zres = json.loads((zd / "results.json").read_text()) if (zd / "results.json").exists() else {}
    pairs = json.loads((d / "pairs.json").read_text())
    ckpts = sorted((d / "adapter-trainer").glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
    steps = json.loads((ckpts[-1] / "trainer_state.json").read_text())["global_step"] if ckpts else ""
    run = f"probe600m-f{a.fraction:g}" + (f"-s{a.seed}" if a.seed != 13 else "")
    base = dict(run=run, date=datetime.date.today().strftime("%d/%m"), model=a.model, lora=a.lora, cap=a.cap,
                steps=steps, corpus_commit=a.corpus_commit, fraction=a.fraction, seed=a.seed)
    langs = sorted({k.split()[2].split("->")[0] for k in res if k.startswith("lora test ")} |
                   {k.split()[2].split("->")[1] for k in res if k.startswith("lora test ")})
    langs = [l for l in langs if l not in a.pivots]
    train = {l: [r for r in read(a.corpus / l / "train.tsv") if r["pivot"] in a.pivots] for l in langs}
    train, _ = drop_held(train, held_pivots(a.corpus))
    pool = {norm(r["ref"]) for rows in train.values() for r in rows}
    rows = []

    def add(l, s, t, setname, src, ref, key, pit=""):
        f = hypfile(d, key)
        if not f.exists():
            return
        hyp = lines(f)
        if len(hyp) != len(src):
            return
        st, rec = stats(hyp, ref), res.get(key, {})
        val = chrf(st)
        zk = key.replace("lora", "zero-shot", 1)
        zf = hypfile(zd, zk)
        zs = chrf(stats(lines(zf), ref)) if zf.exists() and len(lines(zf)) == len(ref) else ""
        ok = "sì" if rec and rec["n"] == len(hyp) and abs(rec.get("chrf++", val) - val) < 0.06 else \
            f"no: results.json n={rec.get('n')} chrF++={rec.get('chrf++')}"
        pv = t if s == l else s
        rows.append(dict(base, variety=l, direction=f"{s}->{t}", test_set=setname, test_id=sha(src, ref), n=len(hyp),
                         train_pairs=pairs.get(f"{l}-{pv}", ""), chrfpp=val, chrf=rec.get("chrf", ""),
                         bleu=rec.get("bleu", ""), zero_shot_chrfpp=zs, se=se(st), verified=ok,
                         source=f"{d.name}/hyp/{f.name}", pivot_in_train=pit))

    for l in langs:
        test = [r for r in read(a.corpus / l / "test.tsv") if r["pivot"] in a.pivots]
        for pv in sorted({r["pivot"] for r in test}):
            sub = [r for r in test if r["pivot"] == pv]
            x, y = [r[l] for r in sub], [r["ref"] for r in sub]
            pit = round(sum(norm(u) in pool for u in y) / len(y), 3)
            add(l, l, pv, a.test_set, x, y, f"lora test {l}->{pv}", pit)
            add(l, pv, l, a.test_set, y, x, f"lora test {pv}->{l}", pit)
    jl = lambda c: [json.loads(x)["text"] for x in open(a.flores_plus / f"{c}.jsonl", encoding="utf-8")]
    fl = {k: jl(v) for k, v in FLORES.items() if (a.flores_plus / f"{v}.jsonl").exists()}
    plus = {**{k: jl(v) for k, v in FLORES_PLUS.items() if (a.flores_plus / f"{v}.jsonl").exists()},
            "it": fl["it"], "en": fl["en"]}
    for key in res:
        mt = re.match(r"lora (flores\+?) (\w+)->(\w+)$", key)
        if not mt:
            continue
        which, s, t = mt.groups()
        refs = fl if which == "flores" else plus
        if s not in refs or t not in refs or not {s, t} & {"it", "en"}:
            continue
        n = res[key]["n"]
        l = s if s not in ("it", "en") else t
        add(l, s, t, ("flores200" if which == "flores" else "flores+") + "-devtest" + ("" if n == 1012 else f"[:{n}]"),
            refs[s][:n], refs[t][:n], key)
    new = not a.out.exists()
    with open(a.out, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows appended to {a.out}")


if __name__ == "__main__":
    main()
