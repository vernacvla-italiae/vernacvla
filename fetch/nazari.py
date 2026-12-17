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
The OCR of the Venetian dictionary is worse, so there a pair is also dropped when the next phrase
runs into the Venetian (". " before a lowercase word, "-F"), the Italian has a lowercase-capital join
or does not open with a letter, or a word is garbled (a tripled letter, "Uu", "hh"), or a word of 3 letters or
more is read once in the book and is unknown to the other sources (fewer than 3 times in their Italian side and, for a
Venetian word, fewer than 2 times in their Venetian side; the Nazari folders are left out, so the result does not
depend on the order of the runs), or the Italian has a stray letter ("j vivajo").
"""
import collections, gzip, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon, WORD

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
RUNIN = re.compile(r"\.\s+[a-zà-ý]|-[A-Z]|\w-\s")
GARBLE = re.compile(r"(\w)\1\1|\bUu|hh", re.I)
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla)$")



def venetian_lexicon(data):
    """Word counts of the Venetian side of every pairs.tsv under data/ but the Nazari folders."""
    c = collections.Counter()
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.name.startswith("nazari-"):
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == "vec":
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def pairs(raw, strict=False):
    text = gzip.open(raw, "rt", encoding="utf-8", errors="replace").read().replace("’", "'").replace("¬", "-")
    if strict:
        data = data_dir()
        it_lex = italian_lexicon(data, [p for p in data.glob("veneto/nazari-*")])
        vec_lex = venetian_lexicon(data)
        freq = collections.Counter(w.lower() for w in WORD.findall(text))
        rare = lambda w, lex, n: len(w) >= 3 and freq[w.lower()] < 2 and lex[w.lower()] < n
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
            if strict and (RUNIN.search(ven) or re.search(r"[a-zà-ý][A-ZÀ-Ý]", it)
                           or not it[:1].isalpha() or GARBLE.search(ven + " " + it)
                           or any(rare(w, it_lex, 3) for w in WORD.findall(it))
                           or any(rare(w, vec_lex, 2) and it_lex[w.lower()] < 3 for w in WORD.findall(ven))
                           or re.search(r"(?:^|\s)[^\W\d_aeoièAEOIÈ]\W?(?=\s|$)", it)):
                continue
            yield ("vec", ven, "it", it, "", 0, head)


for folder, ID in WORKS.items():
    D = data_dir() / "veneto" / folder
    write(D, pairs(D / "raw" / (ID + ".txt.gz"), strict=folder == "nazari-veneziano"))
