"""Guess the language of a text among the varieties, Italian and English: a naive Bayes model on the
character 1-4 grams of each language, written from the parallel data by `build` and read by the
service (langid.json next to app.py).

    python serve/langid.py build <data> <out.json> [--test]

`--test` keeps a tenth of the groups of each source (e.g. a comune, a page) out of the model and
prints the accuracy on their sentences of at least five words, and the most frequent confusions.
With the parallel data of December 2026: 82% right, the right language among the first 3 in 93%; with
MARGIN 0.1 the service gives a language for 77% of the sentences and it is right in 93% of them.
"""
import collections, csv, glob, hashlib, json, math, os, random, sys

N, KEEP, CAP, ALPHA, MARGIN = 4, 5000, 60000, 0.5, 0.1


def grams(text):
    t = " " + " ".join(text.lower().split()) + " "
    return [t[i:i + n] for n in range(1, N + 1) for i in range(len(t) - n + 1)]


def held(group):
    return int(hashlib.md5(group.encode("utf-8")).hexdigest(), 16) % 10 == 0


def read(data):
    by = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(data, "*", "*", "pairs.tsv"))):
        src = os.path.relpath(os.path.dirname(f), data)
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            g = src + "/" + (r.get("group") or "")
            if len((r.get("text") or "").split()) >= 3:
                by[r["lang"]].append((r["text"], g))
            if r.get("pivot") in ("it", "en") and len((r.get("ref") or "").split()) >= 3:
                by[r["pivot"]].append((r["ref"], g))
    return by


def train(samples):
    """One vocabulary for all languages, the most frequent grams of each; a gram outside it counts for
    none, so that a language with little data does not win on the grams it has never seen."""
    counts = {lang: collections.Counter(g for x in xs for g in grams(x)) for lang, xs in samples.items()}
    vocab = set(g for c in counts.values() for g, _ in c.most_common(KEEP))
    model = {}
    for lang, c in counts.items():
        total = sum(n for g, n in c.items() if g in vocab)
        denom = total + ALPHA * len(vocab)
        model[lang] = {"p": {g: round(math.log((c[g] + ALPHA) / denom), 3) for g in vocab if c[g]},
                       "u": round(math.log(ALPHA / denom), 3)}
    return {"vocab": sorted(vocab), "langs": model}


def scores(model, text):
    vocab = model.get("_v") or model.setdefault("_v", set(model["vocab"]))
    gs = [g for g in grams(text) if g in vocab]
    s = {l: sum(m["p"].get(g, m["u"]) for g in gs) for l, m in model["langs"].items()}
    return sorted(s.items(), key=lambda x: x[1], reverse=True), len(gs)


def guess(model, text, k=3):
    return [l for l, _ in scores(model, text)[0][:k]]


def sure(model, text, margin=MARGIN):
    """The language when the best one beats the second by at least `margin` nats per gram, else None."""
    s, n = scores(model, text)
    return s[0][0] if n and (s[0][1] - s[1][1]) / n >= margin else None


def main():
    data, out = sys.argv[2], sys.argv[3]
    test = "--test" in sys.argv
    rng = random.Random(13)
    by = read(data)
    tr, te = {}, {}
    for lang, xs in by.items():
        a = [x for x, g in xs if not (test and held(g))]
        b = [x for x, g in xs if test and held(g) and len(x.split()) >= 5]
        rng.shuffle(a)
        if len(a) >= 200:
            tr[lang] = a[:CAP]
            te[lang] = rng.sample(b, min(300, len(b)))
    model = train(tr)
    json.dump(model, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(model["langs"]), "languages,", len(model["vocab"]), "grams,", os.path.getsize(out) // 1024, "KB")
    if test:
        conf, tot, top3 = collections.Counter(), collections.Counter(), 0
        sure_n = {m: [0, 0] for m in (0.02, 0.05, 0.1, 0.2)}
        for lang, xs in te.items():
            for x in xs:
                g = guess(model, x, 3)
                tot[lang] += 1
                conf[(lang, g[0])] += 1
                top3 += lang in g
                for m in sure_n:
                    z = sure(model, x, m)
                    if z:
                        sure_n[m][0] += 1
                        sure_n[m][1] += z == lang
        T = sum(tot.values())
        ok = sum(conf[(l, l)] for l in tot)
        print(f"accuracy {ok / T:.3f}, in the first 3 {top3 / T:.3f}, on {T} sentences")
        for m, (n, good) in sure_n.items():
            print(f"  sure at margin {m}: {n / T:.2f} of the sentences, right {good / max(n, 1):.3f}")
        for l in sorted(tot, key=lambda l: conf[(l, l)] / tot[l]):
            wrong = [(g, n) for (a, g), n in conf.most_common() if a == l and g != l][:3]
            print(f"  {l:11s} {conf[(l, l)] / tot[l]:.2f} n={tot[l]:4d}  ->", wrong)


if __name__ == "__main__":
    main()
