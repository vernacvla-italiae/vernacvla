"""English for the varieties whose pairs are with Italian only: the Italian side of their corpus
files translated into English by an Italian-English model, so that train_joint.py --mt-en can
train and score the variety with English too.

    python pivot_en.py abr alt apu cal cim cit grk lld luc mol oci_alp sal --corpus corpus \
        --model opus-it-en-ct2 --out <out>/mt-en

The model is Helsinki-NLP/opus-mt-tc-big-it-en (CC BY 4.0) converted to CTranslate2
(ct2-transformers-converter --quantization int8 --copy_files source.spm target.spm vocab.json
tokenizer_config.json special_tokens_map.json). Every Italian sentence of train, valid and test
is translated once, with beam 4, unless the variety already has the same sentence with a real
English reference; a translation that copies its source or is outside a third to three times
its length is dropped. The output, <out>/<lang>.tsv, has the columns of the corpus files and the
split: <lang>, pivot (en), ref (the English), source (the source of the Italian pair, with
"+mt-en"), license, split, it (the Italian it was translated from).

The English of the test rows is a machine translation, not a reference written by a person: its
scores (test-mt in results.json) say how far a model is from what an Italian-English system
writes, and are kept apart from those on real references.

With --score <dir>, the CTranslate2 model of serve/export.py (NLLB-200 with an adapter merged) is
scored instead, on the test rows of <out>, from and into English, and the scores go to
<out>/scores.json as for train_joint.py ("<name> test-mt <s>-><t>").
"""
import argparse
import csv
import json
from pathlib import Path

from vernacvla.nllb import chrfpp, score

SPLITS = ("train", "valid", "test")


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def ct2(model_dir, threads, marian=False):
    import ctranslate2
    from transformers import AutoTokenizer, MarianTokenizer
    tok = (MarianTokenizer if marian else AutoTokenizer).from_pretrained(model_dir)
    return ctranslate2.Translator(str(model_dir), device="cpu", compute_type="int8", intra_threads=threads), tok


def marian(tr, tok, xs, beam=4, bs=64):
    toks = [tok.convert_ids_to_tokens(tok.encode(x)) for x in xs]
    res = tr.translate_batch(toks, beam_size=beam, max_batch_size=bs, max_decoding_length=256)
    return [tok.decode(tok.convert_tokens_to_ids(r.hypotheses[0]), skip_special_tokens=True) for r in res]


def nllb(tr, tok, xs, s, t, beam=5, bs=16):
    from vernacvla.varieties import VARIETIES
    tok.src_lang = VARIETIES[s][1]
    toks = [tok.convert_ids_to_tokens(tok.encode(x)) for x in xs]
    res = tr.translate_batch(toks, target_prefix=[[VARIETIES[t][1]]] * len(toks), beam_size=beam,
                             max_batch_size=bs, max_decoding_length=256)
    return [tok.decode(tok.convert_tokens_to_ids(r.hypotheses[0][1:]), skip_special_tokens=True) for r in res]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("langs", nargs="+")
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--model", type=Path, help="the Italian-English model, CTranslate2")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--score", type=Path, metavar="DIR", help="score this CTranslate2 NLLB model on the test rows")
    ap.add_argument("--name", default="joint", help="with --score: the name of its scores")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    if a.score:
        tr, tok = ct2(a.score, a.threads)
        path = a.out / "scores.json"
        results = json.loads(path.read_text()) if path.exists() else {}
        for l in a.langs:
            rows = [r for r in read(a.out / f"{l}.tsv") if r["split"] == "test"]
            x, y = [r[l] for r in rows], [r["ref"] for r in rows]
            for s, t, src, ref in ((l, "en", x, y), ("en", l, y, x)):
                k = f"{a.name} test-mt {s}->{t}"
                if k in results or not rows:
                    continue
                hyp = nllb(tr, tok, src, s, t)
                bleu, chrf = score(hyp, ref)
                results[k] = {"n": len(src), "bleu": bleu, "chrf": chrf, "chrf++": chrfpp(hyp, ref)}
                path.write_text(json.dumps(results, indent=1))
                print(k, results[k], flush=True)
        return

    tr, tok = ct2(a.model, a.threads, marian=True)
    for l in a.langs:
        rows = {sp: read(a.corpus / l / f"{sp}.tsv") for sp in SPLITS}
        real = {(sp, r[l]) for sp in SPLITS for r in rows[sp] if r["pivot"] == "en"}
        todo = [(sp, r) for sp in SPLITS for r in rows[sp] if r["pivot"] == "it" and (sp, r[l]) not in real]
        italian = sorted({r["ref"] for _, r in todo})
        print(f"{l}: {len(todo)} pairs, {len(italian)} Italian sentences", flush=True)
        english = dict(zip(italian, marian(tr, tok, italian)))
        kept, seen = 0, set()
        with open(a.out / f"{l}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            w.writerow([l, "pivot", "ref", "source", "license", "split", "it"])
            for sp, r in todo:
                it, en = r["ref"], english[r["ref"]].strip()
                if not en or en == it or not 1 / 3 <= len(en) / len(it) <= 3 or (sp, r[l], en) in seen:
                    continue
                seen.add((sp, r[l], en))
                w.writerow([r[l], "en", en, r["source"] + "+mt-en", r["license"], sp, it])
                kept += 1
        print(f"{l}: {kept} pairs with English written", flush=True)


if __name__ == "__main__":
    main()
