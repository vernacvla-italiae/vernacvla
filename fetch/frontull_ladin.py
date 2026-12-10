"""Frontull & Moser 2024 Val Badia test sets 1-3 and South Tyrol weather lld-de (HF sfrontull); no license stated / CC BY-SA 4.0 (weather). Needs pyarrow."""
import json, os, re, sys

import pyarrow.parquet as pq

L = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "ladino")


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


SETS = {"stiftungsparkasse-lld_valbadia-ita": "statut.parquet",
        "autonomia-lld_valbadia-ita": "autonomia.parquet",
        "pinocchio-lld_valbadia-ita": "pinocchio.parquet"}
for name, fn in SETS.items():
    t = pq.read_table(os.path.join(L, name, "raw", fn)).to_pylist()
    # official test sets of the paper: sentence-level human translations
    write((["lld", r["translation"]["lld_valbadia"], "it", r["translation"]["ita"], "test", "1", ""]
           for r in t), os.path.join(L, name, "pairs.tsv"))

name = "south-tyrol-weather-lld-deu"
with open(os.path.join(L, name, "raw", "test.jsonl"), encoding="utf-8") as f:
    # weather bulletins written separately in each language: loose alignment
    write((["lld", d["lld"], "de", d["de"], "test", "0", ""]
           for d in (json.loads(x)["translation"] for x in f if x.strip())), os.path.join(L, name, "pairs.tsv"))
