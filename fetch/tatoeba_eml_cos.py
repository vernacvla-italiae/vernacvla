"""Tatoeba sentences in Emilian-Romagnol (egl) and Corsican (cos) with their direct Italian and English translations,
from the per-language exports (CC BY 2.0 FR), in the way of tatoeba_nw.py. --download keeps, of the large Italian
and English sentence files, only the sentences linked to ours (into emiliano/tatoeba/raw); the exports are
streamed, not stored.

    python fetch/tatoeba_eml_cos.py [<data>] [--download]
"""
import bz2, gzip, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://downloads.tatoeba.org/exports/per_language"
LANGS = {"egl": ("eml", "emiliano"), "cos": ("cos", "corso")}  # Tatoeba code: (our code, folder)
PIVOTS = {"ita": "it", "eng": "en"}
LINKED = DATA / "emiliano/tatoeba/raw"


def get(url):
    time.sleep(8)  # crawl delay of tatoeba.org
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600)


def download():
    need = set()
    for l, (_, folder) in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        raw.mkdir(parents=True, exist_ok=True)
        for name in [f"{l}_sentences"] + [f"{l}-{p}_links" for p in PIVOTS]:
            fn = raw / f"{name}.tsv.gz"
            if not fn.exists():
                fn.write_bytes(gzip.compress(bz2.decompress(get(f"{BASE}/{l}/{name}.tsv.bz2").read())))
            if name.endswith("_links"):
                need |= {r.split("\t")[1] for r in read_lines(fn)}
    for p in PIVOTS:
        fn = LINKED / f"{p}_linked.tsv.gz"
        if fn.exists():
            continue
        dec, rest, keep = bz2.BZ2Decompressor(), b"", []
        with get(f"{BASE}/{p}/{p}_sentences.tsv.bz2") as r:
            while chunk := r.read(1 << 20):
                lines = (rest + dec.decompress(chunk)).split(b"\n")
                rest = lines.pop()
                keep += [x for x in lines if x.split(b"\t", 1)[0].decode() in need]
        keep += [rest] if rest and rest.split(b"\t", 1)[0].decode() in need else []
        fn.write_bytes(gzip.compress(b"".join(x + b"\n" for x in keep)))
        print(p, len(keep), "linked sentences", file=sys.stderr)


def read_lines(fn):
    return [r for r in gzip.decompress(fn.read_bytes()).decode("utf-8").splitlines() if r]


def main():
    if "--download" in sys.argv:
        download()
    piv = {p: {r[0]: r[2] for r in map(lambda x: x.split("\t"), read_lines(LINKED / f"{p}_linked.tsv.gz"))}
           for p in PIVOTS}
    for l, (code, folder) in LANGS.items():
        raw = DATA / folder / "tatoeba/raw"
        sent = {r[0]: r[2] for r in (x.split("\t") for x in read_lines(raw / f"{l}_sentences.tsv.gz"))}
        rows = []
        for p, pc in PIVOTS.items():
            for a, b in (x.split("\t") for x in read_lines(raw / f"{l}-{p}_links.tsv.gz")):
                if a in sent and b in piv[p]:
                    rows.append((code, sent[a], pc, piv[p][b], "", 0, f"tatoeba-{a}"))
        print("==", l, file=sys.stderr)
        write(DATA / folder / "tatoeba", rows)


main()
