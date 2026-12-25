"""Write the two targeted test sets of the hints (vernacvla/hints.py), kept out of training: polysemy and sayings.

    python hints_tests.py --tables hints --corpus corpus --out data/hints-tests

polysemy.tsv: for each variety, the words that the dictionary gives 2 or more distinct Italian senses (after
the grouping of hints.py) and that our parallel data attest in at least 2 of them, with up to --per-sense
sentences (pivot Italian) per sense whose Italian side has exactly that sense, those of validation and test
first; sense_freq counts the training pairs left with the word and that sense. The rows drawn from training
are dropped from it by train_joint.py --hints-holdout. polysemy-contrastive.tsv: the same sentences with the word of
the sense replaced by the first gloss of each other sense, when the Italian has the gloss as written.
sayings.tsv: about 1 in 10 of the sayings with an Italian equivalent of each variety, drawn by the MD5 of the
saying (so that its copies in several sources fall together), alone and inside the sentences of our data
that contain it, with its literal translation when the dictionary has one (chrf_eq_lit: chrF of the
equivalent against it); train_joint.py --hints-holdout drops from training every pair with one of them.
"""
import argparse
import collections
import csv
import hashlib
import json
import random
import re
from pathlib import Path

from vernacvla.hints import SAYING_MATCH, Hints, _bigrams, found, key, words


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def write(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def chrf(a, b):
    from sacrebleu.metrics import CHRF
    return CHRF().sentence_score(a, [b]).score


def polysemy(h, corpus, langs, per_sense, min_attested, max_words):
    """The sentences (pivot Italian, every split) with a word of 2 or more senses whose Italian has exactly one
    of them, for the words with at least 2 senses attested min_attested times each (at most max_words words per
    variety, those with sentences of validation and test first); at most per_sense sentences per sense,
    validation and test first, then drawn by a fixed seed. The others with the word count as training frequency."""
    rows, contrast = [], []
    for l in langs:
        fw = h.fwd(l)
        if not fw or not (corpus / l).exists():
            continue
        common = h.common.get(l, set())
        poly = {k: v["it"] for k, v in fw.items() if len(v.get("it", [])) >= 2 and k not in common}
        items = collections.defaultdict(list)
        for split in ("test", "valid", "train"):
            for r in read(corpus / l / f"{split}.tsv"):
                if r["pivot"] != "it":
                    continue
                rk = None
                for w in dict.fromkeys(words(r[l])):
                    k = key(w)
                    if k not in poly:
                        continue
                    rk = rk or [key(x) for x in words(r["ref"])]
                    hit = [i for i, sense in enumerate(poly[k]) if any(found(g, rk) for g in sense)]
                    if len(hit) == 1:
                        items[k].append((hit[0], w, r, split))
        rng = random.Random(0)
        keep = {}
        for k in sorted(items):
            by = collections.defaultdict(list)
            for it in items[k]:
                by[it[0]].append(it)
            by = {i: v for i, v in by.items() if len(v) >= min_attested}
            if len(by) >= 2:                      # the data attest 2 senses at least
                keep[k] = by
        ks = sorted(keep)
        rng.shuffle(ks)
        ks.sort(key=lambda k: -sum(x[3] != "train" for v in keep[k].values() for x in v))
        for k in sorted(ks[:max_words]):
            by = keep[k]
            senses = poly[k]
            for i in sorted(by):
                held = [x for x in by[i] if x[3] != "train"]
                train = [x for x in by[i] if x[3] == "train"]
                pick = held[:per_sense] + rng.sample(train, max(0, min(per_sense - len(held), len(train))))
                freq = sum(x[3] == "train" for x in by[i]) - sum(x[3] == "train" for x in pick)
                for _, w, r, split in pick:
                    n = len(rows)
                    rows.append([n, l, w, i, json.dumps(senses, ensure_ascii=False), freq, r[l], r["ref"], split, r["source"]])
                    # contrastive: the gloss of the sense as written in the Italian, replaced by each other sense
                    toks = re.findall(r"\w+|\W+", r["ref"])
                    at = [j for j, t in enumerate(toks) if any(key(t) == key(g) and " " not in g for g in senses[i])]
                    if len(at) != 1:
                        continue
                    for o, other in enumerate(senses):
                        alt = next((g for g in other if " " not in g), None)
                        if o == i or not alt:
                            continue
                        t = toks[at[0]]
                        alt = alt.capitalize() if t[:1].isupper() else alt
                        contrast.append([n, o, alt, "".join(toks[:at[0]] + [alt] + toks[at[0] + 1:])])
    return rows, contrast


def sayings(h, corpus, langs, share):
    rows, held = [], 0
    for l in langs:
        say = h.sayings(l)[0]
        if not say:
            continue
        chosen = {}
        for s, lit, eq in say:
            k = re.sub(r"(.)\1+", r"\1", "".join(c for c in key(s) if c.isalpha()))
            if int(hashlib.md5(k.encode()).hexdigest(), 16) % round(1 / share) == 0:
                chosen.setdefault(k, (s, lit, eq))
        held += len(chosen)
        for s, lit, eq in chosen.values():
            rows.append([len(rows), l, "alone", s, lit, eq, round(chrf(eq, lit), 1) if lit else "", s, "", ""])
        # the sentences of our data that contain a held-out saying and say more than it
        grams = [(c, _bigrams(c[0])) for c in chosen.values()]
        index = collections.defaultdict(list)
        for c, g in grams:
            for x in g:
                index[x].append((c, g))
        if (corpus / l).exists():
            for split in ("train", "valid", "test"):
                for r in read(corpus / l / f"{split}.tsv"):
                    if r["pivot"] != "it":
                        continue
                    g = _bigrams(r[l])
                    for (s, lit, eq), sg in {id(c): (c, sg) for x in g for c, sg in index.get(x, ())}.values():
                        if len(words(r[l])) >= len(words(s)) + 3 and len(g & sg) / len(sg) >= SAYING_MATCH:
                            rows.append([len(rows), l, "sentence", s, lit, eq, round(chrf(eq, lit), 1) if lit else "", r[l],
                                         r["ref"], split])
    return rows, held


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", type=Path, required=True, help="the tables of python -m vernacvla.hints compile")
    ap.add_argument("--corpus", type=Path, default=Path("corpus"))
    ap.add_argument("--out", type=Path, default=Path("data/hints-tests"))
    ap.add_argument("--per-sense", type=int, default=3, help="sentences per sense of a word at most")
    ap.add_argument("--min-attested", type=int, default=2, help="sentences that attest a sense at least")
    ap.add_argument("--max-words", type=int, default=100, help="polysemous words per variety at most")
    ap.add_argument("--share", type=float, default=0.1, help="share of the sayings of each variety held out")
    a = ap.parse_args()
    h = Hints(a.tables)
    langs = sorted(p.stem for p in (a.tables / "fwd").glob("*.json"))
    a.out.mkdir(parents=True, exist_ok=True)
    rows, contrast = polysemy(h, a.corpus, langs, a.per_sense, a.min_attested, a.max_words)
    write(a.out / "polysemy.tsv", ["id", "lang", "word", "sense", "senses", "sense_freq", "src", "ref", "split", "source"], rows)
    write(a.out / "polysemy-contrastive.tsv", ["id", "sense", "gloss", "ref"], contrast)
    srows, held = sayings(h, a.corpus, langs, a.share)
    write(a.out / "sayings.tsv", ["id", "lang", "kind", "saying", "literal", "equivalent", "chrf_eq_lit", "src", "ref", "split"], srows)
    print(f"polysemy: {len(rows)} sentences, {len({(r[1], key(r[2])) for r in rows})} words, "
          f"{len({r[0] for r in contrast})} with {len(contrast)} contrasts; sayings: {held} held out, "
          f"{sum(r[2] == 'sentence' for r in srows)} sentences with one")


if __name__ == "__main__":
    main()
