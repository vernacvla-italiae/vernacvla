"""Tatoeba sentences in Ligurian, Piedmontese and Lombard with their direct Italian and English translations, from
the per-language exports (CC BY 2.0 FR). --download keeps, of the large Italian and English sentence files, only the
sentences linked to ours; the exports are streamed, not stored."""
import bz2, csv, gzip, io, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://downloads.tatoeba.org/exports/per_language"
LANGS = {"lij": "ligure", "pms": "piemontese", "lmo": "lombardo"}
PIVOTS = {"ita": "it", "eng": "en"}


def get(url):
    time.sleep(8)  # crawl delay of tatoeba.org
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()


def tsv(data):
    return [r for r in csv.reader(io.StringIO(bz2.decompress(data).decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE)]


def download():
    need = set()
    for l, folder in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        raw.mkdir(parents=True, exist_ok=True)
        for name in [f"{l}_sentences"] + [f"{l}-{p}_links" for p in PIVOTS]:
            fn = raw / f"{name}.tsv.gz"
            if not fn.exists():
                fn.write_bytes(gzip.compress(bz2.decompress(get(f"{BASE}/{l}/{name}.tsv.bz2"))))
            if name.endswith("_links"):
                need |= {r.split("\t")[1] for r in gzip.decompress(fn.read_bytes()).decode("utf-8").splitlines() if r}
    for p in PIVOTS:
        fn = DATA / "ligure/tatoeba/raw" / f"{p}_linked.tsv.gz"
        if fn.exists():
            continue
        rows = [r for r in tsv(get(f"{BASE}/{p}/{p}_sentences.tsv.bz2")) if r[0] in need]
        fn.write_bytes(gzip.compress("".join("\t".join(r) + "\n" for r in rows).encode("utf-8")))
        print(p, len(rows), "linked sentences", file=sys.stderr)


def read(fn):
    return [r.split("\t") for r in gzip.decompress(fn.read_bytes()).decode("utf-8").splitlines() if r]


def main():
    if "--download" in sys.argv:
        download()
        return
    piv = {}
    for p, code in PIVOTS.items():
        piv[p] = {r[0]: r[2] for r in read(DATA / "ligure/tatoeba/raw" / f"{p}_linked.tsv.gz")}
    for l, folder in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        sent = {r[0]: r[2] for r in read(raw / f"{l}_sentences.tsv.gz")}
        rows = []
        for p, code in PIVOTS.items():
            for a, b in read(raw / f"{l}-{p}_links.tsv.gz"):
                if a in sent and b in piv[p]:
                    rows.append((l, sent[a], code, piv[p][b], "", 0, f"tatoeba-{a}"))
        print("==", l, file=sys.stderr)
        write(DATA / folder / "tatoeba", rows)


main()
