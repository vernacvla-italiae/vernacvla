"""The validated Neapolitan-Italian lexicon (115 entries) of the Neapolitan Spoken Corpus of
M. Cacioli on Hugging Face: each Neapolitan token of the corpus with its Italian equivalent, checked
by native speakers ("chiagnere", "piangere"; "aiere", "ieri").

    python fetch/nsc_lessico.py <data> [--download]

One pair per entry with the first Italian equivalent (italian_equivalent). group = part of speech,
clean=0 (single words, function words with several readings).
"""
import csv, gzip, io, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "nsc-lessico")
URL = ("https://huggingface.co/datasets/michaelcacioli/Neapolitan-Spoken-Corpus/resolve/main/"
       "lexicon/lexicon_115.csv")
RAW = os.path.join(D, "raw", "lexicon_115.csv.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(URL, headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

rows = []
for r in csv.DictReader(io.StringIO(gzip.open(RAW, "rt", encoding="utf-8").read())):
    nap, it = r["neapolitan_token"].strip(), r["italian_equivalent"].strip()
    if nap and it:
        rows.append(("nap", nap, "it", it, "", 0, r["pos"].strip()))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
