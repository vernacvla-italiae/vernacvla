"""Phrases of the Dizionario veneziano-italiano (2nd edition, Belluno, 1876) and of the Dizionario
vicentino-italiano (Oderzo, 1876) of Giulio Nazari, from the OCR of the scans on the Internet
Archive; each goes to its own folder.

    python fetch/nazari.py <data> [--download]

An entry is a paragraph "Headword, Italian equivalents", followed by its phrases after spaced
hyphens, each written "Venetian phrase, Italian phrase" ("Cocolon, carizzevole - Esser el cocolon
dela mama, essere il beniamino, il cucco."). A paragraph that does not open with a headword continues the
previous entry (page breaks). The phrase is split at its first comma; what follows a
semicolon (a further phrase without hyphen) and remarks in parentheses are dropped, the Italian is cut where the
next entry runs in (a capital, a period, a hyphen), and phrases of one word are not kept. The OCR has errors, so the pairs are not clean; group is the headword.
"""
import gzip, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

WORKS = {"nazari-veneziano": "NazariDizionarioVenezianoItaliano",
         "nazari-vicentino": "NazariDizionarioVicentinoItaliano"}
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
    for folder, ID in WORKS.items():
        raw = data_dir() / "veneto" / folder / "raw" / (ID + ".txt.gz")
        raw.parent.mkdir(parents=True, exist_ok=True)
        files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        time.sleep(1)
        raw.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))
        time.sleep(1)

HEAD = re.compile(r"^[^\w]*([A-ZÀ-Ý][\wàèéìòóù']*)\s*[,.]")
BAD = re.compile(r"[\d{}\[\]<>|■=*•♦\\/^~#%&@_()«»\"]|\bV\.")
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla)$")



def pairs(raw):
    text = gzip.open(raw, "rt", encoding="utf-8", errors="replace").read().replace("’", "'").replace("¬", "-")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    head = ""
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        m = HEAD.match(para)
        if m:
            head = m.group(1)
        segs = re.split(r"(?:^|\s)[-–]\s*", para)
        for seg in segs[1:]:
            seg = re.sub(r"\([^()]*\)", " ", seg.split(";")[0]).strip(" .,:")
            if not seg[:1].isupper() or "," not in seg:
                continue
            ven, it = (" ".join(s.split()).strip(" .,:") for s in seg.split(",", 1))
            it = re.split(r"-\s|\.\s|\s(?=[A-ZÀ-Ý])", it)[0].strip(" .,:")   # the next entry, run in
            if BAD.search(ven + " " + it) or len(ven.split()) < 2 or END.search(it) or not it:
                continue
            yield ("vec", ven, "it", it, "", 0, head)


for folder, ID in WORKS.items():
    D = data_dir() / "veneto" / folder
    write(D, pairs(D / "raw" / (ID + ".txt.gz")))
