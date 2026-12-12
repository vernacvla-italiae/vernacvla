"""Score an adapter on the test files of the papers we compare with, each as those papers use it.

    python bench.py --data <data> --adapter runs/joint/adapter --out runs/joint/bench.json \
        --flores ../flores200_dataset --flores-plus <data>/comuni/flores_plus/devtest

Our own test sets (train_joint.py) mix sources and drop or add rows; the published numbers are on
precise files, so each benchmark here is read raw, with no filter, and scored on its own:

  frontull  Ladin of Val Badia, the three test sets of Frontull and Moser (LoResMT 2024), lld<->it
  valer     Fassa Ladin, test_id and test_ood of Valer et al. (CLiC-it 2024), with it and en
  pms       Piedmontese, the 140 sentences of Vico and Libovický in the file of Panchenko (CLiC-it
            2026), it<->pms, against the volunteers' spelling and the one brought to the standard;
            Panchenko's own outputs are scored too, as a reference
  zenamt    Ligurian, the ZenaMT test set (Haberland et al., SIGUL 2024), with it and en
  flores+   FLORES+ devtest of every variety it has, with it and en
  llimba    Sardinian as LLiMba scores it: FLORES-200 dev, with en, it and es, greedy decoding

Every score has BLEU (13a), spBLEU (flores200 tokenizer, as NLLB reports), chrF and chrF++, and the
same once more with the apostrophes ’ ‘ written as ' in output and reference (the NLLB tokenizer
cannot write ’, and LiLa scores so); "copy" is the source itself scored as a translation, the floor.
Scores go to --out as soon as computed, and the translations next to it, in bench-hyp/.
"""
import argparse
import ast
import csv
import json
from pathlib import Path

from build import clean
from vernacvla.nllb import DEFAULT_MODEL, load_base, translate


def metrics(hyp, ref):
    from sacrebleu.metrics import BLEU, CHRF
    out = {"n": len(hyp)}
    for tag, h, r in (("", hyp, ref), ("unified ", [clean(x) for x in hyp], [clean(x) for x in ref])):
        out[tag + "bleu"] = round(BLEU().corpus_score(h, [r]).score, 2)
        out[tag + "spbleu"] = round(BLEU(tokenize="flores200").corpus_score(h, [r]).score, 2)
        out[tag + "chrf"] = round(CHRF().corpus_score(h, [r]).score, 2)
        out[tag + "chrf++"] = round(CHRF(word_order=2).corpus_score(h, [r]).score, 2)
    return out


def parquet(path):
    import pandas as pd
    return pd.read_parquet(path).to_dict("records")


def both(name, a, b, x, y, label=None, **kw):
    """The two directions between languages a and b of the aligned lists x and y (a named `label` in the keys)."""
    la = label or a
    return [dict(name=f"{name} {la}->{b}", src=a, tgt=b, x=x, refs={"": y}, **kw),
            dict(name=f"{name} {b}->{la}", src=b, tgt=a, x=y, refs={"": x}, **kw)]


def benchmarks(a):
    d = a.data
    for test, f in (("stiftungsparkasse", "stiftungsparkasse-lld_valbadia-ita/raw/statut.parquet"),
                    ("autonomia", "autonomia-lld_valbadia-ita/raw/autonomia.parquet"),
                    ("pinocchio", "pinocchio-lld_valbadia-ita/raw/pinocchio.parquet")):
        rows = [r["translation"] if isinstance(r["translation"], dict) else ast.literal_eval(r["translation"])
                for r in parquet(d / "ladino" / f)]
        yield from both(f"frontull {test}", "lld", "it", [r["lld_valbadia"] for r in rows], [r["ita"] for r in rows])
    for test in ("test_id", "test_ood"):
        with open(d / f"ladino/fassano-valer/raw/{test}.tsv", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))
        for pv, col in (("it", "italian"), ("en", "english")):
            yield from both(f"valer {test}", "lld_fassan", pv, [r["ladin"] for r in rows], [r[col] for r in rows])
    with open(d / "piemontese/pms-wiki-mined-corpora/it-pms_test_translations.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    it = [r["source"] for r in rows]
    refs = {"original ": [r["reference"] for r in rows], "standard ": [r["reference_std_revised"] for r in rows]}
    published = {k: [r[k] for r in rows] for k in rows[0] if k.startswith("NLLB")}
    yield dict(name="pms it->pms", src="it", tgt="pms", x=it, refs=refs, published=published)
    yield dict(name="pms pms->it", src="pms", tgt="it", x=refs["original "], refs={"": it})
    for pv, col in (("it", "ita"), ("en", "eng")):
        rows = parquet(d / f"ligure/zenamt/sentence-{col}-lij/test-00000-of-00001.parquet")
        yield from both("zenamt", "lij", pv, [r["lij"] for r in rows], [r[col] for r in rows])
    if a.flores_plus:
        lines = lambda c: [json.loads(x)["text"] for x in open(a.flores_plus / f"{c}.jsonl", encoding="utf-8")]
        codes = [("lij", "lij_Latn"), ("lmo", "lmo_Latn"), (a.east, "lmo_Latn_east2276"), ("scn", "scn_Latn"), ("srd", "srd_Latn"),
                 ("vec", "vec_Latn"), ("fur", "fur_Latn"), ("oci", "oci_Latn"), ("lld", "lld_Latn"), ("lld_gherd", "lld_Latn_gard1241")]
        for l, c in codes:
            for pv, pc in (("it", "ita_Latn"), ("en", "eng_Latn")):
                yield from both("flores+", l, pv, lines(c), lines(pc), label=c)
    if a.flores:
        lines = lambda c: (a.flores / "dev" / f"{c}.dev").read_text(encoding="utf-8").splitlines()
        for pv, pc in (("en", "eng_Latn"), ("it", "ita_Latn"), ("es", "spa_Latn")):
            yield from both("llimba flores200-dev", "srd", pv, lines("srd_Latn"), lines(pc), beams=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--adapter", help="the LoRA adapter to score; without it, the base model")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", type=Path, required=True, help="JSON file of the scores")
    ap.add_argument("--flores", type=Path, help="FLORES-200 folder (with dev/), for the LLiMba setting")
    ap.add_argument("--flores-plus", type=Path, help="FLORES+ devtest folder, <code>.jsonl")
    ap.add_argument("--east", default="lmo_east", help="token of eastern Lombard (lmo for adapters trained before the split)")
    ap.add_argument("--only", nargs="*", help="benchmarks whose name starts with one of these words")
    ap.add_argument("--batch", type=int, default=32)
    a = ap.parse_args()

    res = json.loads(a.out.read_text()) if a.out.exists() else {}
    hdir = a.out.parent / "bench-hyp"
    hdir.mkdir(parents=True, exist_ok=True)
    model, tok = load_base(a.model, adapter=a.adapter)
    for b in benchmarks(a):
        if a.only and not b["name"].startswith(tuple(a.only)):
            continue
        for tag, ref in b["refs"].items():
            if f"copy {tag}{b['name']}" not in res:
                res[f"copy {tag}{b['name']}"] = metrics(b["x"], ref)
        for sys, hyp in b.get("published", {}).items():
            for tag, ref in b["refs"].items():
                res.setdefault(f"{sys} {tag}{b['name']}", metrics(hyp, ref))
        if all(f"{tag}{b['name']}" in res for tag in b["refs"]):
            continue
        hyp = translate(model, tok, b["x"], b["src"], b["tgt"], bs=a.batch, beams=b.get("beams", 5))
        (hdir / (b["name"].replace(" ", "_").replace(">", "") + ".txt")).write_text(
            "\n".join(h.replace("\n", " ") for h in hyp) + "\n", encoding="utf-8")
        for tag, ref in b["refs"].items():
            res[f"{tag}{b['name']}"] = metrics(hyp, ref)
            r, c = res[f"{tag}{b['name']}"], res[f"copy {tag}{b['name']}"]
            print(f"{tag}{b['name']}  n={r['n']}  BLEU={r['bleu']}  chrF++={r['chrf++']}  (copy {c['chrf++']})")
        a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
