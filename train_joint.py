"""Fine-tune one NLLB-200 adapter on all the varieties together, so that it translates between
any two of them, Italian and English, and score every direction.

    python train_joint.py lij lmo lld scn --corpus corpus --data <data> --out runs \
        --model facebook/nllb-200-3.3B --flores ../flores200_dataset/devtest --zero-shot

Training joins, for each variety, its pairs with Italian and English (at most --cap per
direction, drawn by a fixed seed) and the direct pairs between varieties of the OLDI Seed,
whose sentences are aligned across languages; a pair is left out when either side is in the
validation or test set of its variety, and when its Italian or English sentence is held out by any
variety in --corpus (or is in the FLORES-200 devtest of --flores), since the multiparallel sources
give the same Italian sentence in several varieties. A variety with no direct pairs (Ladin) is
translated into the others zero-shot.

Scores: each variety with its pivots on its own test set (and, with --mt-en, with the English that
pivot_en.py wrote for the varieties paired with Italian only, as "test-mt"); on the FLORES-200 devtest, for the
varieties NLLB-200 covers, every pair of languages, and every pair of varieties both directly
and through Italian (two steps of the same model). Directions without a reference (Ladin with
the other varieties) are written to samples.tsv, 50 sentences each, for a reader to judge.
With --flores-plus, the FLORES+ devtest of the varieties NLLB-200 lacks or covers in another form
(eastern Lombard, Gherdëina Ladin) is scored with Italian and English as well, to compare with
the papers that report on it. Each score goes to <out>/joint/results.json as soon as it is computed; a run cut short
resumes from its last checkpoint and skips the scores already there.

With --hints (the tables of `python -m vernacvla.hints compile`), the source of every training pair gets the
hints of vernacvla/hints.py (senses of the dictionary, Italian equivalents of sayings; none for half of the
pairs), the sayings with an equivalent enter as pairs of their own, and every score is computed twice, without
and with hints ("<name>+hints"). --hints-holdout drops from training the pairs with a held-out saying, and
--hints-tests scores the targeted test sets of hints_tests.py (polysemy, contrastive polysemy, sayings).
"""
import argparse
import collections
import csv
import itertools
import json
import random
import shutil
from pathlib import Path

from build import Near, capital, clean, drop_held, held_pivots, norm
from vernacvla.varieties import NEW
from vernacvla.hints import Hints, Sayings, found, key, words
from vernacvla.nllb import (ATTN, ATTN_FFN, LANG, DEFAULT_MODEL, attach_lora, average_adapters, build_dataset, chrfpp,
                            finetune, load_base, load_ct2, logprob, logprob_ct2, score, translate, translate_ct2,
                            translate_mbr)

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
    ap.add_argument("--ct2-device", default="cpu", choices=("cpu", "cuda"), help="with --ct2: where it runs (int8 in both)")
    # lexical hints (vernacvla/hints.py), proposals A and B of "Conoscenza lessicale nel training"
    ap.add_argument("--hints", type=Path, help="tables of python -m vernacvla.hints compile: train with hints, score "
                    "without and with them")
    ap.add_argument("--hints-off", choices=("words", "sayings"), action="append", default=[],
                    help="leave out the hints of the words (A) or of the sayings (B)")
    ap.add_argument("--hints-repeat", type=int, default=3,
                    help="each saying with its Italian equivalent enters as a pair this many times, in both directions")
    ap.add_argument("--hints-holdout", type=Path, help="folder of hints_tests.py: its polysemy sentences and the pairs with "
                    "one of its sayings are not trained")
    ap.add_argument("--hints-tests", type=Path, help="folder of hints_tests.py: score polysemy and sayings")
    ap.add_argument("--bf16", action="store_true", help="on the CPU, train with the weights in bf16 and bf16 autocast "
                    "(fp32 otherwise; on the GPU fp16 in any case)")
    # the scaling probe (reports/scaling, section 7): Italian and English only, a nested share of each direction
    ap.add_argument("--pivots", nargs="+", help="train and score only the pairs with these pivots (e.g. it en)")
    ap.add_argument("--no-direct", action="store_true", help="no direct pairs between varieties (OLDI Seed, DIRECT)")
    ap.add_argument("--fraction", type=float, default=1.0,
                    help="keep this share of the pairs drawn for each direction: a prefix of the same draw, so that "
                         "the pairs of 0.25 are among those of 0.5, and those among the pairs of 1")
    ap.add_argument("--time-limit", type=float, metavar="HOURS",
                    help="stop training after this time with a checkpoint, without scoring (run again to resume)")
    ap.add_argument("--train-only", action="store_true", help="save the adapter without scoring it (score it later "
                    "with --eval-only, e.g. on its CTranslate2 export with --ct2)")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    hints = Hints(a.hints, words_on="words" not in a.hints_off, sayings_on="sayings" not in a.hints_off) if a.hints else None

    train = {l: read(a.corpus / l / "train.tsv") for l in a.langs}
    test = {l: read(a.corpus / l / "test.tsv") for l in a.langs}
    if a.pivots:
        train = {l: [r for r in rows if r["pivot"] in a.pivots] for l, rows in train.items()}
        test = {l: [r for r in rows if r["pivot"] in a.pivots] for l, rows in test.items()}
    held = {l: {r[l] for s in ("valid", "test") for r in read(a.corpus / l / f"{s}.tsv")} for l in a.langs}
    # the pivot sentences held out by any variety, and those of the FLORES-200 devtest scored here, are in no
    # training pair (nor in the back-translations, the English by machine, the replay and the sayings below)
    flores_piv = [x for pv in ("it", "en") if a.flores and (a.flores / f"{LANG[pv]}.devtest").exists()
                  for x in (a.flores / f"{LANG[pv]}.devtest").read_text(encoding="utf-8").splitlines()]
    piv_held = held_pivots(a.corpus, flores_piv)
    train, dropped = drop_held(train, piv_held)
    print("training pairs dropped, their pivot sentence is held out by a variety:", dropped)
    # the targeted test sets: every pair whose variety side has one of their sayings, or is one of their
    # polysemy sentences, is kept out of training
    holdout, poly_held = collections.defaultdict(set), set()
    if a.hints_holdout:
        for r in read(a.hints_holdout / "sayings.tsv"):
            holdout[r["lang"]].add(r["saying"])
        poly_held = {(r["lang"], r["src"]) for r in read(a.hints_holdout / "polysemy.tsv")}
    holdout = {l: Sayings(v) for l, v in holdout.items()}
    out_of = lambda l, x: (l, x) in poly_held or (l in holdout and x in holdout[l])
    if a.hints_holdout:
        n = sum(len(v) for v in train.values())
        train = {l: [r for r in rows if not out_of(l, r[l])] for l, rows in train.items()}
        print(f"--hints-holdout: {n - sum(len(v) for v in train.values())} training pairs dropped")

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
            rows = rows[:round(a.fraction * len(rows))]
            x, y = [r[l] for r in rows], [r["ref"] for r in rows]
            directions += [(x, y, l, pv), (y, x, pv, l)]
            count[f"{l}-{pv}"] = len(rows)
    # back-translations: synthetic source, real variety; only into the variety, at most as many as the real pairs
    for l in a.langs if a.bt else []:
        if (a.bt / f"{l}.tsv").exists():
            bt = [r for r in read(a.bt / f"{l}.tsv") if not out_of(l, r[l]) and norm(r["ref"]) not in piv_held]
            for pv in sorted({r["pivot"] for r in bt}):
                rows = [r for r in bt if r["pivot"] == pv]
                rows = rng.sample(rows, min(a.cap, count.get(f"{l}-{pv}", 0), len(rows)))
                directions.append(([r["ref"] for r in rows], [r[l] for r in rows], pv, l))
                count[f"bt {pv}-{l}"] = len(rows)
    # English by machine (pivot_en.py), both ways, only as many as the real English pairs lack to reach --cap
    mt = {l: read(a.mt_en / f"{l}.tsv") for l in a.langs if a.mt_en and (a.mt_en / f"{l}.tsv").exists()}
    for l, rows in mt.items():
        rows = [r for r in rows if r["split"] == "train" and r[l] not in held[l] and not out_of(l, r[l])
                and norm(r["ref"]) not in piv_held and norm(r.get("it", "")) not in piv_held]
        rows = rng.sample(rows, max(0, min(a.cap - count.get(f"{l}-en", 0), len(rows))))
        x, y = [r[l] for r in rows], [r["ref"] for r in rows]
        directions += [(x, y, l, "en"), (y, x, "en", l)]
        count[f"mt {l}-en"] = len(rows)
    # replay: what the base model already translates, so that the adapter does not forget it
    for l in a.langs if a.replay else []:
        if (a.replay / f"{l}.tsv").exists():
            rp = [r for r in read(a.replay / f"{l}.tsv")
                  if not out_of(l, r["src"] if r["src_lang"] == l else r["tgt"])
                  and norm(r["tgt"] if r["src_lang"] == l else r["src"]) not in piv_held]
            for s, t in sorted({(r["src_lang"], r["tgt_lang"]) for r in rp}):
                pv = t if s == l else s
                rows = [r for r in rp if (r["src_lang"], r["tgt_lang"]) == (s, t)]
                rows = rng.sample(rows, min(max(round(a.replay_frac * count.get(f"{l}-{pv}", 0)), a.replay_min), len(rows)))
                directions.append(([r["src"] for r in rows], [r["tgt"] for r in rows], s, t))
                count[f"replay {s}-{t}"] = len(rows)
    seed = {l: None if a.no_direct else oldi(a.data, l) for l in a.langs}
    for l1, l2 in itertools.combinations([l for l in a.langs if seed[l]], 2):
        keep = [(s, t) for s, t in zip(seed[l1], seed[l2]) if s not in held[l1] and t not in held[l2]]
        x, y = [s for s, _ in keep], [t for _, t in keep]
        directions += [(x, y, l1, l2), (y, x, l2, l1)]
        count[f"{l1}-{l2}"] = len(keep)
    for (l1, l2), (f, k1, k2) in DIRECT.items():
        if l1 in a.langs and l2 in a.langs and (a.data / f).exists() and not a.no_direct:
            near = Near(t for l in (l1, l2) for t in held[l])
            keep = [(x, y) for x, y in direct(a.data, f, k1, k2) if x not in near and y not in near]
            keep = rng.sample(keep, min(a.cap, len(keep)))
            x, y = [s for s, _ in keep], [t for _, t in keep]
            directions += [(x, y, l1, l2), (y, x, l2, l1)]
            count[f"{l1}-{l2}"] = len(keep)
    if hints and not a.eval_only:
        # the hints go after the data are drawn, with a generator of their own, so that the pairs are those of
        # the same run without hints
        hrng, stats = random.Random(a.seed + 1), collections.Counter()
        directions = [([x + hints.train_suffix(x, y, s, t, hrng, stats) for x, y in zip(xs, ys)], ys, s, t)
                      for xs, ys, s, t in directions]
        # B: each saying with its Italian equivalent, always with its hint, both ways (the pairs with the literal
        # translation, already in the corpus, teach the translation without the hint)
        for l in a.langs if hints.sayings_on else []:
            say = [r for r in hints.sayings(l)[0] if not out_of(l, r[0]) and norm(r[2]) not in piv_held]
            for src, tgt, s, t in (([r[0] for r in say], [r[2] for r in say], l, "it"),
                                   ([r[2] for r in say], [r[0] for r in say], "it", l)):
                if src:
                    xs = [x + hints.train_suffix(x, y, s, t, hrng, stats, keep=True)
                          for _ in range(a.hints_repeat) for x, y in zip(src, tgt)]
                    directions.append((xs, tgt * a.hints_repeat, s, t))
                    count[f"sayings {s}-{t}"] = len(xs)
        print(f"hints: {stats['hinted']} of {stats['pairs']} sources hinted, {stats['words']} words, "
              f"{stats['attested']} with a sense found in the target, {stats['sayings']} sayings")
        print("examples:", *[x for d in directions for x in d[0][:50] if " || " in x][:8], sep="\n  ")
    print("pairs per direction:", count, "examples:", sum(len(d[0]) for d in directions))

    out = a.out / a.run
    out.mkdir(parents=True, exist_ok=True)
    if hints and not a.eval_only:
        # the tables go with the adapter, so that the export and the server read the same ones
        shutil.copytree(a.hints, out / "hints", dirs_exist_ok=True)
    path = out / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    if not a.eval_only:
        (out / "pairs.json").write_text(json.dumps(count, indent=1))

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

    state = {"hinted": False}   # evaluate() and targeted() translate with hints when it is True

    def tr(model, tok, x, s, t):
        if state["hinted"]:
            x = [u + hints.suffix(u, s, t) for u in x]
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

    def targeted(model, tok, name):
        """The test sets of hints_tests.py: polysemy (the share of translations with the sense of the reference
        and none of the other senses, also for the senses seen at most 20 times in training), contrastive
        polysemy (the share of sentences whose reference scores higher than every copy with another sense),
        the polysemy accuracy also on the sentences drawn from validation and test only ("clean", which a model
        trained without --hints-holdout has not seen),
        and sayings (chrF++ against the Italian equivalent and against the literal translation, and the share
        of translations closer to the equivalent among the sayings whose two differ)."""
        def save(k, v, hyp=None):
            if hyp is not None:
                hdir = out / "hyp"
                hdir.mkdir(exist_ok=True)
                (hdir / (k.replace(" ", "_").replace(">", "") + ".txt")).write_text("\n".join(hyp) + "\n", encoding="utf-8")
            results[k] = v
            path.write_text(json.dumps(results, indent=1))
            print(k, v)
        pol = [r for r in read(a.hints_tests / "polysemy.tsv") if r["lang"] in a.langs]
        k = f"{name} polysemy"
        if pol and k not in results:
            hyp = []
            for l in sorted({r["lang"] for r in pol}):
                rows = [r for r in pol if r["lang"] == l]
                hyp += list(zip(rows, tr(model, tok, [r["src"] for r in rows], l, "it")))
            res = collections.Counter()
            for r, hy in hyp:
                hk, senses, i = [key(w) for w in words(hy)], json.loads(r["senses"]), int(r["sense"])
                right = any(found(g, hk) for g in senses[i])
                wrong = any(found(g, hk) for o, sense in enumerate(senses) if o != i for g in sense)
                rare, clean = int(r["sense_freq"]) <= 20, r["split"] != "train"
                res["n_clean"] += clean
                res["acc_clean"] += right and not wrong and clean
                res["n"] += 1
                res["n_rare"] += rare
                res["right"] += right
                res["wrong"] += wrong
                res["acc"] += right and not wrong
                res["acc_rare"] += right and not wrong and rare
            v = {"n": res["n"], "acc": round(res["acc"] / res["n"], 4), "right": round(res["right"] / res["n"], 4),
                 "wrong": round(res["wrong"] / res["n"], 4), "n_rare": res["n_rare"],
                 "acc_rare": round(res["acc_rare"] / max(res["n_rare"], 1), 4), "n_clean": res["n_clean"],
                 "acc_clean": round(res["acc_clean"] / max(res["n_clean"], 1), 4)}
            save(k, v, [h for _, h in hyp])
        con = read(a.hints_tests / "polysemy-contrastive.tsv") if pol else []
        k = f"{name} polysemy-contrastive"
        if con and k not in results:
            by = {r["id"]: r for r in pol}
            con = [c for c in con if c["id"] in by]
            ids = sorted({c["id"] for c in con}, key=int)
            lp = {}
            for l in sorted({by[i]["lang"] for i in ids}):
                mine = [i for i in ids if by[i]["lang"] == l]
                src = [by[i]["src"] for i in mine] + [by[c["id"]]["src"] for c in con if by[c["id"]]["lang"] == l]
                ref = [by[i]["ref"] for i in mine] + [c["ref"] for c in con if by[c["id"]]["lang"] == l]
                if state["hinted"]:
                    src = [u + hints.suffix(u, l, "it") for u in src]
                sc = (logprob_ct2 if a.ct2 else logprob)(model, tok, src, ref, l, "it", bs=a.eval_batch)
                keys = mine + [(c["id"], c["sense"]) for c in con if by[c["id"]]["lang"] == l]
                lp.update(zip(keys, sc))
            ok = sum(all(lp[i] > lp[(c["id"], c["sense"])] for c in con if c["id"] == i) for i in ids)
            save(k, {"n": len(ids), "acc": round(ok / len(ids), 4)})
        if not (a.hints_tests / "sayings.tsv").exists():
            return
        say = [r for r in read(a.hints_tests / "sayings.tsv") if r["lang"] in a.langs]
        for kind in ("alone", "sentence"):
            rows = [r for r in say if r["kind"] == kind]
            k = f"{name} sayings-{kind}"
            if not rows or k in results:
                continue
            hyp = []
            for l in sorted({r["lang"] for r in rows}):
                mine = [r for r in rows if r["lang"] == l]
                hyp += list(zip(mine, tr(model, tok, [r["src"] for r in mine], l, "it")))
            # with a literal translation that differs from the equivalent: which of the two the translation is closer to
            lit = [(r, h) for r, h in hyp if r["literal"]]
            fig = [(r, h) for r, h in lit if float(r["chrf_eq_lit"]) < 50]
            from sacrebleu.metrics import CHRF
            c = CHRF(word_order=2)
            closer = sum(c.sentence_score(h, [r["equivalent"]]).score > c.sentence_score(h, [r["literal"]]).score for r, h in fig)
            v = {"n": len(hyp), "chrf++ equivalent": chrfpp([h for _, h in hyp], [r["equivalent"] for r, _ in hyp]),
                 "n_literal": len(lit), "n_figurative": len(fig), "closer to equivalent": round(closer / max(len(fig), 1), 4)}
            if lit:
                v["chrf++ literal"] = chrfpp([h for _, h in lit], [r["literal"] for r, _ in lit])
            if kind == "sentence":
                v["chrf++ ref"] = chrfpp([h for _, h in hyp], [r["ref"] for r, _ in hyp])
            save(k, v, [h for _, h in hyp])
        # from Italian: the equivalent into the saying of the variety
        rows = [r for r in say if r["kind"] == "alone"]
        k = f"{name} sayings-from-it"
        if rows and k not in results:
            hyp = []
            for l in sorted({r["lang"] for r in rows}):
                mine = [r for r in rows if r["lang"] == l]
                hyp += list(zip(mine, tr(model, tok, [r["equivalent"] for r in mine], "it", l)))
            save(k, {"n": len(hyp), "chrf++ saying": chrfpp([h for _, h in hyp], [r["saying"] for r, _ in hyp])},
                 [h for _, h in hyp])

    def evaluate_all(model, tok, name):
        """evaluate() and targeted(), without hints and, with --hints, with them."""
        for hinted in (False, True) if hints else (False,):
            state["hinted"] = hinted
            n = name + ("+hints" if hinted else "")
            evaluate(model, tok, n)
            if a.hints_tests:
                targeted(model, tok, n)
        state["hinted"] = False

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
        model, tok = load_ct2(str(a.ct2), *a.ct2_threads, device=a.ct2_device) if a.ct2 else load_base(a.model, adapter=str(adapter))
        evaluate_all(model, tok, a.eval_only)
        return
    import torch
    model, tok = load_base(a.model, dtype=torch.bfloat16 if a.bf16 else None)
    if a.zero_shot:
        evaluate_all(model, tok, "zero-shot")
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
        if hints:   # hinted as the training pairs, with a generator of their own
            drng = random.Random(1)
            pairs = [([u + hints.train_suffix(u, v, s, t, drng) for u, v in zip(xs, ys)], ys, s, t) for xs, ys, s, t in pairs]
        dev = build_dataset(tok, pairs, seed=0)
    done = finetune(ft, tok, build_dataset(tok, directions, seed=a.seed), out_dir=str(out / "adapter"), epochs=a.epochs,
                    lr=a.lr, batch_size=a.batch, grad_accum=a.accum, save="steps", save_steps=500, max_steps=a.max_steps,
                    seed=a.seed, keep=a.keep, dev=dev, bf16=a.bf16,
                    stop_after=a.time_limit * 3600 if a.time_limit else None)
    if done is None:
        return
    if a.train_only:
        return
    evaluate_all(ft, tok, "lora")
    if not a.no_pivot:
        samples(ft, tok)


if __name__ == "__main__":
    main()
