"""Tatoeba sentences in Venetian and Friulian with their direct Italian and English translations, from the
per-language exports (CC BY 2.0 FR). --download keeps, of the large Italian and English sentence files, only the
sentences linked to ours; the exports are streamed, not stored. Ladin (lld) is left out: its 85 sentences are in
the unified Ladin Dolomitan spelling, not in the language of one valley, and only 8 have a translation; Cimbrian
has no export.

    python fetch/tatoeba_nordest.py <data> [--download]
"""
import bz2, csv, gzip, io, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") \
    else pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://downloads.tatoeba.org/exports/per_language"
LANGS = {"vec": "veneto", "fur": "friulano"}
PIVOTS = {"ita": "it", "eng": "en"}
PIV = DATA / "veneto/tatoeba/raw"


def get(url):
    time.sleep(8)  # crawl delay of tatoeba.org
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900).read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def tsv(data):
    return [r for r in csv.reader(io.StringIO(bz2.decompress(data).decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE)]


def download():
    need = set()
    for l, folder in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        for name in [f"{l}_sentences"] + [f"{l}-{p}_links" for p in PIVOTS]:
            fn = raw / f"{name}.tsv.gz"
            if not fn.exists():
                data = get(f"{BASE}/{l}/{name}.tsv.bz2")
                if data is None:
                    print("no", name, file=sys.stderr)
                    continue
                raw.mkdir(parents=True, exist_ok=True)
                fn.write_bytes(gzip.compress(bz2.decompress(data)))
            if name.endswith("_links"):
                need |= {r.split("\t")[1] for r in gzip.decompress(fn.read_bytes()).decode("utf-8").splitlines() if r}
    PIV.mkdir(parents=True, exist_ok=True)
    for p in PIVOTS:
        fn = PIV / f"{p}_linked.tsv.gz"
        if fn.exists():
            continue
        rows = [r for r in tsv(get(f"{BASE}/{p}/{p}_sentences.tsv.bz2")) if r[0] in need]
        fn.write_bytes(gzip.compress("".join("\t".join(r) + "\n" for r in rows).encode("utf-8")))
        print(p, len(rows), "linked sentences", file=sys.stderr)


def read(fn):
    return [r.split("\t") for r in gzip.decompress(fn.read_bytes()).decode("utf-8").splitlines() if r] if fn.exists() else []


def main():
    if "--download" in sys.argv:
        download()
        return
    piv = {p: {r[0]: r[2] for r in read(PIV / f"{p}_linked.tsv.gz")} for p in PIVOTS}
    for l, folder in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        sent = {r[0]: r[2] for r in read(raw / f"{l}_sentences.tsv.gz")}
        rows = []
        for p, code in PIVOTS.items():
            for a, b in read(raw / f"{l}-{p}_links.tsv.gz"):
                if a in sent and b in piv[p]:
                    rows.append((l, sent[a], code, piv[p][b], "", 0, f"tatoeba-{a}"))
        print("==", l, len(sent), "sentences", file=sys.stderr)
        if rows:
            write(DATA / folder / "tatoeba", rows)


main()
