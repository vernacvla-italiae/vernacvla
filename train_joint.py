"""Fine-tune one NLLB-200 adapter on all the varieties together, so that it translates between
any two of them, Italian and English, and score every direction.

    python train_joint.py lij lmo lld scn --corpus corpus --data <data> --out runs \
        --model facebook/nllb-200-3.3B --flores ../flores200_dataset/devtest --zero-shot

Training joins, for each variety, its pairs with Italian and English (at most --cap per
direction, drawn by a fixed seed) and the direct pairs between varieties of the OLDI Seed,
whose sentences are aligned across languages; a pair is left out when either side is in the
validation or test set of its variety. A variety with no direct pairs (Ladin) is translated
into the others zero-shot.

Scores: each variety with its pivots on its own test set (and, with --mt-en, with the English that
pivot_en.py wrote for the varieties paired with Italian only, as "test-mt"); on the FLORES-200 devtest, for the
varieties NLLB-200 covers, every pair of languages, and every pair of varieties both directly
and through Italian (two steps of the same model). Directions without a reference (Ladin with
the other varieties) are written to samples.tsv, 50 sentences each, for a reader to judge.
With --flores-plus, the FLORES+ devtest of the varieties NLLB-200 lacks or covers in another form
(eastern Lombard, Gherdëina Ladin) is scored with Italian and English as well, to compare with
the papers that report on it. Each score goes to <out>/joint/results.json as soon as it is computed; a run cut short
resumes from its last checkpoint and skips the scores already there.
"""
import argparse
import csv
import itertools
import json
import random
from pathlib import Path

from build import Near, capital, clean
from vernacvla.varieties import NEW
from vernacvla.nllb import (ATTN, ATTN_FFN, LANG, DEFAULT_MODEL, attach_lora, average_adapters, build_dataset, chrfpp,
                            finetune, load_base, load_ct2, score, translate, translate_ct2, translate_mbr)

SEED = {"it": "ita", "en": "eng"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


# direct pairs between two varieties, besides those of the OLDI Seed: (variety, variety): (file, key, key)
DIRECT = {("lld", "lld_gherd"): ("ladino/lld_valbadia-lld_gherd/dizionar-lvb-lgh.parquet", "lld_valbadia", "lld_gherd")}


def direct(data, f, k1, k2):
    """The pairs of a dictionary aligned on its Italian, cleaned as build.py cleans dictionary examples."""
    import ast
    import pandas as pd
    out = []
    for t in pd.read_parquet(data / f)["translation"]:
        t = ast.literal_eval(t) if isinstance(t, str) else t
        x, y = clean(t[k1]), clean(t[k2])
        if len(x.split()) >= 3 and x[:1].islower() and y[:1].islower():
            x, y = capital(x), capital(y)
        out.append((x, y))
    return out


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
    ap.add_argument("--source-cap", type=int,
                    help="at most N pairs per source and direction, before --cap (so that one large source does not crowd out the others)")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--accum", type=int, default=1)
    ap.add_argument("--eval-batch", type=int, default=32)
    ap.add_argument("--flores", type=Path)
    ap.add_argument("--flores-plus", type=Path, help="folder of FLORES+ devtest files, <code>.jsonl")
    ap.add_argument("--zero-shot", action="store_true")
    # short ablations: a named run, a fixed number of steps, the LoRA shape, no pivot scores
    ap.add_argument("--run", default="joint", help="subfolder of --out for this run")
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--lora-r", type=int, default=32)
    ap.add_argument("--lora-ffn", action="store_true", help="LoRA on the feed-forward layers too")
    ap.add_argument("--bt", type=Path, help="folder of back-translations, <lang>.tsv from backtranslate.py")
    ap.add_argument("--replay", type=Path, help="folder of translations by the base model, <lang>.tsv from replay.py")
    ap.add_argument("--mt-en", type=Path,
                    help="folder of pivot_en.py: English written by machine for the varieties paired with Italian only; "
                         "its training rows top up the real English pairs to --cap, its test rows are scored as test-mt")
    ap.add_argument("--replay-min", type=int, default=0,
                    help="replay pairs per direction at least this many (a variety with no real pairs, such as oci)")
    ap.add_argument("--replay-frac", type=float, default=0.15,
                    help="replay pairs per direction, as a fraction of the real pairs of that variety and pivot")
    ap.add_argument("--dev", type=int, metavar="N",
                    help="keep the checkpoint with the lowest loss on N validation pairs per direction")
    ap.add_argument("--seed", type=int, default=13, help="sampling and data order (repeat a run to measure noise)")
    ap.add_argument("--freeze-new-tokens", action="store_true", help="keep the added language tokens equal to their seed")
    ap.add_argument("--train-native", action="store_true",
                    help="train the language tokens NLLB-200 already has for the varieties (scn, lij, lmo, ...) too")
    ap.add_argument("--langid", type=Path,
                    help="langid.json of serve/langid.py: each score gets the share of translations guessed in another language")
    ap.add_argument("--no-pivot", action="store_true",
                    help="score FLORES only from and into it/en: no variety->variety scores, no samples")
    ap.add_argument("--eval-cap", type=int,
                    help="score only N sentences of each test direction (drawn by a fixed seed across its sources) and the first N of FLORES")
    ap.add_argument("--keep", type=int, default=2, help="checkpoints kept (every 500 steps), for --average")
    # scoring a trained run again, without training: a name for its scores, MBR, checkpoint averaging
    ap.add_argument("--eval-only", metavar="NAME", help="score the adapter of --run under NAME, without training")
    ap.add_argument("--mbr", type=int, help="with --eval-only: MBR decoding over the N best of a beam of width N")
    ap.add_argument("--average", type=int, help="with --eval-only: average the last N checkpoints of the run")
    ap.add_argument("--ct2", type=Path, help="with --eval-only: score instead the CTranslate2 export in this folder "
                    "(serve/export.py), on the CPU with int8 weights, as the server translates")
    ap.add_argument("--ct2-threads", type=int, nargs=2, default=(1, 0), metavar=("REPLICAS", "THREADS"),
                    help="with --ct2: replicas of the model working in parallel, and threads for each")
    a = ap.parse_args()
    rng = random.Random(a.seed)

    train = {l: read(a.corpus / l / "train.tsv") for l in a.langs}
    test = {l: read(a.corpus / l / "test.tsv") for l in a.langs}
    held = {l: {r[l] for s in ("valid", "test") for r in read(a.corpus / l / f"{s}.tsv")} for l in a.langs}

    directions, count = [], {}
    for l in a.langs:
        for pv in sorted({r["pivot"] for r in train[l]}):
            rows = [r for r in train[l] if r["pivot"] == pv]
            if a.source_cap:
                by = {}
                for r in rows:
                    by.setdefault(r["source"], []).append(r)
                rows = [r for src in sorted(by) for r in rng.sample(by[src], min(a.source_cap, len(by[src])))]
            rows = rng.sample(rows, min(a.cap, len(rows)))
            x, y = [r[l] for r in rows], [r["ref"] for r in rows]
            directions += [(x, y, l, pv), (y, x, pv, l)]
            count[f"{l}-{pv}"] = len(rows)
    # back-translations: synthetic source, real variety; only into the variety, at most as many as the real pairs
    for l in a.langs if a.bt else []:
        if (a.bt / f"{l}.tsv").exists():
            bt = read(a.bt / f"{l}.tsv")
            for pv in sorted({r["pivot"] for r in bt}):
                rows = [r for r in bt if r["pivot"] == pv]
                rows = rng.sample(rows, min(a.cap, count.get(f"{l}-{pv}", 0), len(rows)))
                directions.append(([r["ref"] for r in rows], [r[l] for r in rows], pv, l))
                count[f"bt {pv}-{l}"] = len(rows)
    # English by machine (pivot_en.py), both ways, only as many as the real English pairs lack to reach --cap
    mt = {l: read(a.mt_en / f"{l}.tsv") for l in a.langs if a.mt_en and (a.mt_en / f"{l}.tsv").exists()}
    for l, rows in mt.items():
        rows = [r for r in rows if r["split"] == "train" and r[l] not in held[l]]
        rows = rng.sample(rows, max(0, min(a.cap - count.get(f"{l}-en", 0), len(rows))))
        x, y = [r[l] for r in rows], [r["ref"] for r in rows]
        directions += [(x, y, l, "en"), (y, x, "en", l)]
        count[f"mt {l}-en"] = len(rows)
    # replay: what the base model already translates, so that the adapter does not forget it
    for l in a.langs if a.replay else []:
        if (a.replay / f"{l}.tsv").exists():
            rp = read(a.replay / f"{l}.tsv")
            for s, t in sorted({(r["src_lang"], r["tgt_lang"]) for r in rp}):
                pv = t if s == l else s
                rows = [r for r in rp if (r["src_lang"], r["tgt_lang"]) == (s, t)]
                rows = rng.sample(rows, min(max(round(a.replay_frac * count.get(f"{l}-{pv}", 0)), a.replay_min), len(rows)))
                directions.append(([r["src"] for r in rows], [r["tgt"] for r in rows], s, t))
                count[f"replay {s}-{t}"] = len(rows)
    seed = {l: oldi(a.data, l) for l in a.langs}
    for l1, l2 in itertools.combinations([l for l in a.langs if seed[l]], 2):
        keep = [(s, t) for s, t in zip(seed[l1], seed[l2]) if s not in held[l1] and t not in held[l2]]
        x, y = [s for s, _ in keep], [t for _, t in keep]
        directions += [(x, y, l1, l2), (y, x, l2, l1)]
        count[f"{l1}-{l2}"] = len(keep)
    for (l1, l2), (f, k1, k2) in DIRECT.items():
        if l1 in a.langs and l2 in a.langs and (a.data / f).exists():
            near = Near(t for l in (l1, l2) for t in held[l])
            keep = [(x, y) for x, y in direct(a.data, f, k1, k2) if x not in near and y not in near]
            keep = rng.sample(keep, min(a.cap, len(keep)))
            x, y = [s for s, _ in keep], [t for _, t in keep]
            directions += [(x, y, l1, l2), (y, x, l2, l1)]
            count[f"{l1}-{l2}"] = len(keep)
    print("pairs per direction:", count, "examples:", sum(len(d[0]) for d in directions))

    out = a.out / a.run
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
    # FLORES+ variants: (name, language token, file); Italian and English from the same folder
    plus = {}
    if a.flores_plus:
        jsonl = lambda c: [json.loads(x)["text"] for x in open(a.flores_plus / f"{c}.jsonl", encoding="utf-8")]
        east = "lmo_east" if "lmo_east" in a.langs else "lmo"   # eastern Lombard has its own token since it was split from lmo
        for name, l, code in (("lmo_east", east, "lmo_Latn_east2276"), ("lld_gard", "lld_gherd", "lld_Latn_gard1241"), ("lld_badia", "lld", "lld_Latn")):
            if l in a.langs and (a.flores_plus / f"{code}.jsonl").exists():
                plus[name] = (l, jsonl(code))
        if plus:
            plus_ref = {"it": jsonl("ita_Latn"), "en": jsonl("eng_Latn")}

    lid = None
    if a.langid:
        import importlib.util
        spec = importlib.util.spec_from_file_location("langid", Path(__file__).parent / "serve" / "langid.py")
        langid = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(langid)
        lid = json.load(open(a.langid, encoding="utf-8"))

    def put(k, hyp, ref, n):
        # the translations are kept too, so that the scores can be recomputed per source (e.g. on an official test set)
        hdir = out / "hyp"
        hdir.mkdir(exist_ok=True)
        (hdir / (k.replace(" ", "_").replace(">", "") + ".txt")).write_text("\n".join(h.replace("\n", " ") for h in hyp) + "\n", encoding="utf-8")
        bleu, chrf = score(hyp, ref)
        results[k] = {"n": n, "bleu": bleu, "chrf": chrf, "chrf++": chrfpp(hyp, ref)}
        if lid:
            # off target: the translations that the language guesser is sure are in another language
            t = {"lld_gard": "lld_gherd", "lld_badia": "lld"}.get(k.split("->")[-1], k.split("->")[-1])
            sure = [langid.sure(lid, h) for h in hyp if len(h.split()) >= 3]
            results[k]["off"] = round(sum(g is not None and g != t for g in sure) / max(len(sure), 1), 3)
        path.write_text(json.dumps(results, indent=1))
        print(f"{k}  n={n}  BLEU={bleu}  chrF={chrf}  chrF++={results[k]['chrf++']}" + (f"  off={results[k]['off']}" if lid else ""))

    def tr(model, tok, x, s, t):
        if a.ct2:
            return translate_ct2(model, tok, x, s, t, bs=a.eval_batch)
        if a.mbr:
            return translate_mbr(model, tok, x, s, t, n=a.mbr, bs=a.eval_batch)
        return translate(model, tok, x, s, t, bs=a.eval_batch)

    def evaluate(model, tok, name):
        for l in a.langs:
            for pv in sorted({r["pivot"] for r in test[l]}):
                rows = [r for r in test[l] if r["pivot"] == pv]
                if a.eval_cap and len(rows) > a.eval_cap:   # the test files are in source order: draw across them
                    rows = [rows[i] for i in sorted(random.Random(0).sample(range(len(rows)), a.eval_cap))]
                x, y = [r[l] for r in rows], [r["ref"] for r in rows]
                for s, t, src, ref in ((l, pv, x, y), (pv, l, y, x)):
                    k = f"{name} test {s}->{t}"
                    if k not in results:
                        put(k, tr(model, tok, src, s, t), ref, len(src))
        # against English written by machine: kept apart from the scores on real references
        for l, rows in mt.items():
            rows = [r for r in rows if r["split"] == "test"]
            x, y = [r[l] for r in rows], [r["ref"] for r in rows]
            for s, t, src, ref in ((l, "en", x, y), ("en", l, y, x)):
                k = f"{name} test-mt {s}->{t}"
                if k not in results and rows:
                    put(k, tr(model, tok, src, s, t), ref, len(src))
        for s, t in itertools.permutations(flores, 2):
            big = (s in ("it", "en")) + (t in ("it", "en"))
            if big == 2 or (big == 0 and a.no_pivot):
                continue
            k = f"{name} flores {s}->{t}"
            if k not in results:
                x, y = flores[s][:a.eval_cap], flores[t][:a.eval_cap]
                put(k, tr(model, tok, x, s, t), y, len(x))
        for v, (l, x) in plus.items():
            for pv, y in plus_ref.items():
                for s, t, src, ref, ks, kt in ((l, pv, x, y, v, pv), (pv, l, y, x, pv, v)):
                    k = f"{name} flores+ {ks}->{kt}"
                    if k not in results:
                        src, ref = src[:a.eval_cap], ref[:a.eval_cap]
                        put(k, tr(model, tok, src, s, t), ref, len(src))
        for s, t in ([] if a.no_pivot else itertools.permutations(varieties, 2)):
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

    if a.eval_only:
        adapter = out / "adapter"
        if a.average:
            ckpts = sorted((out / "adapter-trainer").glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
            adapter = average_adapters([str(c) for c in ckpts[-a.average:]], str(out / f"adapter-avg{a.average}"))
        model, tok = load_ct2(str(a.ct2), *a.ct2_threads) if a.ct2 else load_base(a.model, adapter=str(adapter))
        evaluate(model, tok, a.eval_only)
        return
    model, tok = load_base(a.model)
    if a.zero_shot:
        evaluate(model, tok, "zero-shot")
    native = [LANG[l] for l in a.langs if a.train_native and l not in ("it", "en") and LANG[l] not in NEW]
    ft = attach_lora(model, r=a.lora_r, alpha=2 * a.lora_r, targets=ATTN_FFN if a.lora_ffn else ATTN,
                     tok=None if a.freeze_new_tokens else tok, native=native)
    dev = None
    if a.dev:
        pairs = []
        for l in a.langs:
            valid = read(a.corpus / l / "valid.tsv")
            for pv in sorted({r["pivot"] for r in valid}):
                rows = [r for r in valid if r["pivot"] == pv]
                rows = [rows[i] for i in sorted(random.Random(0).sample(range(len(rows)), min(a.dev, len(rows))))]
                x, y = [r[l] for r in rows], [r["ref"] for r in rows]
                pairs += [(x, y, l, pv), (y, x, pv, l)]
        dev = build_dataset(tok, pairs, seed=0)
    finetune(ft, tok, build_dataset(tok, directions, seed=a.seed), out_dir=str(out / "adapter"), epochs=a.epochs, lr=a.lr,
             batch_size=a.batch, grad_accum=a.accum, save="steps", save_steps=500, max_steps=a.max_steps,
             seed=a.seed, keep=a.keep, dev=dev)
    evaluate(ft, tok, "lora")
    if not a.no_pivot:
        samples(ft, tok)


if __name__ == "__main__":
    main()
