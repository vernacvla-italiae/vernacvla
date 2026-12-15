"""Phrases of the Vocabolario parmigiano-italiano of Carlo Malaspina (Parma, Carmignani, 1856-1859, 4 volumes,
public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/malaspina.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Parmesan phrase. [Label.] Italian rendering. Comment."
("Parer 'na saraca. Esser magro allampanato", "Tirar l'acqua al so molén. Tirar l'acqua al suo mulino"); the pair
kept is the Parmesan phrase with the Italian up to the first full stop, semicolon, colon or bracket, after the
labels ("T. de' Giuoc.", "Fig.", "Prov."). Proverbs printed in small capitals are put in sentence case. Headwords,
cross references, explanations, Parmesan sides with words ending in -o or -e and pairs with misread words are left
out as described in _periodvocab.py: a Parmesan word is taken as misread when read fewer than 3 times in the 4
volumes, an Italian word when also read fewer than 3 times in the Italian side of the other sources of data/. The
OCR has errors, so the pairs are not clean; group is the headword as read by the OCR (small capitals are often
misread).
"""
import gzip, sys, pathlib, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs

# one Google scan per volume: A-C, D-L, M-R, S-Z
IDS = ["vocabolarioparm00malagoog", "vocabolarioparm03malagoog", "vocabolarioparm05malagoog",
       "vocabolarioparm04malagoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "malaspina"
OWN = [DATA / "emiliano" / "malaspina", DATA / "emiliano" / "foresti"]   # folders read by _periodvocab
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]

if "--download" in sys.argv:
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)

if __name__ == "__main__":
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    write(D, (("eml", d, "it", i, "", 0, h) for d, i, h in pairs(texts, 3, 3, italian_lexicon(DATA, OWN))))
