"""Fascian Ladin MT dataset (GitHub jo-valer/machine-translation-ladin-fascian, Valer et al. CLiC-it 2024); MIT."""
import csv, os, re, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "ladino", "fassano-valer")


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keep(t, r):
    if not t or not r or t == r:
        return False
    if min(sum(c.isalpha() for c in t), sum(c.isalpha() for c in r)) < 3:
        return False
    return 1 / 3 <= len(t) / len(r) <= 3


def write(rows, path):
    seen, n = set(), 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            r = [norm(str(x)) for x in r]
            if keep(r[1], r[3]) and tuple(r[:4]) not in seen:
                seen.add(tuple(r[:4]))
                f.write("\t".join(r) + "\n")
                n += 1
    print(path, n)


def rows():
    for fn, split in (("train", "train"), ("dev", "valid"), ("test_id", "test"), ("test_ood", "test")):
        with open(os.path.join(D, "raw", fn + ".tsv"), encoding="utf-8", newline="") as f:
            for d in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                for piv, key in (("it", "italian"), ("en", "english")):
                    if d.get(key):
                        yield ["lld", d["ladin"], piv, d[key], split, "1", d["resource"]]


write(rows(), os.path.join(D, "pairs.tsv"))
