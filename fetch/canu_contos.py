"""The verse fables of Pinuccio Canu, Contos chena tempus (Domus de Janas, 2002), in the Logudorese of
Buddusò, each stanza with the stanza of the Italian verse translation printed after the fable, from
the PDF with text that the Regione Sardegna published on SardegnaCultura.

    python fetch/canu_contos.py <data> [--download]

Each fable (pages 11-97 of the PDF) is printed in Sardinian, title and stanzas of four lines
separated by blank lines, and then in Italian, with the title on the line before the first stanza
("Su corvu e su matzone" ... "Il corvo e la volpe"). The pages are monolingual, so consecutive pages
in the same language form a run; a Sardinian run and the Italian run after it are paired when they
have the same number of lines, the title being the one or two lines left over by the stanzas of four
lines (the blank lines between stanzas are not always in the text layer), and then stanza by stanza;
the stanza lines are joined with " / ". The glossary at the end of the book (words and idioms of the
fables with their Italian sense, "A bellu a bellu, Piano piano, lentamente") is added with group
canu-glossariu, without the literal renderings that follow "Lett.". The translation is close, line
by line within the stanza, but in free verse: clean=0, group = canu-<Sardinian title>.
"""
import gzip, json, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "canu-contos")
RAW = os.path.join(D, "raw", "contos.jsonl.gz")
URL = ("https://web.archive.org/web/{ts}id_/"
       "http://www.sardegnacultura.it/documenti/7_13_20061114125019.pdf")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
PAGES = (11, 97)
GLOSSARY = (101, 117)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    cdx = urllib.request.Request("https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 "7_13_20061114125019.pdf&filter=statuscode:200&limit=1&fl=timestamp",
                                 headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "c.pdf")
        req = urllib.request.Request(URL.format(ts=ts), headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p in list(range(PAGES[0], PAGES[1] + 1)) + list(range(GLOSSARY[0], GLOSSARY[1] + 1)):
                t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True,
                                   text=True).stdout
                out.write(json.dumps({"p": p, "text": t}, ensure_ascii=False) + "\n")

WORD = re.compile(r"[^\W\d_]+")
SRD = set("su sa sos sas est sunt chi cun de in ca at ant nd ’e unu una non li los las isse issa tando "
          "pro dae a che bi b’at mi ti si nos bos fit fint".split())
ITA = set("il lo la i gli le di del della dei che con per da un una non è sono era si ci ne nel nella "
          "al alla come lui lei suo sua quando poi anche".split())


def lang(text):
    ws = [w.lower() for w in WORD.findall(text)]
    s = sum(w in SRD for w in ws) + sum(w.endswith(("u", "os", "as")) for w in ws)
    i = sum(w in ITA for w in ws) + sum(w.endswith(("o", "e", "i")) and w not in SRD for w in ws)
    return "S" if s > i else "I"


def stanzas(text):
    out = []
    for block in re.split(r"\n\s*\n", text):
        ls = [" ".join(l.split()) for l in block.splitlines()]
        ls = [l for l in ls if l and not re.fullmatch(r"\d+", l)]
        if ls:
            out.append(ls)
    return out


def runs():
    pages = [json.loads(l) for l in gzip.open(RAW, "rt", encoding="utf-8")]
    pages = [pg for pg in pages if pg["p"] <= PAGES[1]]
    cur, kind = [], None
    for pg in pages:
        st = stanzas(pg["text"])
        if not st:
            continue
        k = lang(pg["text"])
        if k != kind and cur:
            yield kind, cur
            cur = []
        kind = k
        cur += st
    if cur:
        yield kind, cur


def rows():
    rs = list(runs())
    for (k1, a), (k2, b) in zip(rs, rs[1:]):
        if (k1, k2) != ("S", "I"):
            continue
        ja, jb = [l for s in a for l in s], [l for s in b for l in s]
        t = len(ja) % 4                                    # the title takes one or two lines
        if len(ja) != len(jb) or t not in (1, 2):
            continue
        group = f"canu-{' '.join(ja[:t])}"
        yield "srd", " ".join(ja[:t]), "ita", " ".join(jb[:t]), "", 0, group
        for i in range(t, len(ja), 4):
            yield "srd", " / ".join(ja[i:i + 4]), "ita", " / ".join(jb[i:i + 4]), "", 0, group


def glossary():
    """(Sardinian, Italian) of the glossary: "abbarrare, rimanere, restare." or an idiom with its
    sense and a literal rendering ("A s'iscarada, A faccia tosta. Lett. Alla sfacciata.")."""
    pages = [json.loads(l) for l in gzip.open(RAW, "rt", encoding="utf-8")]
    entries = []
    for pg in pages:
        if pg["p"] < GLOSSARY[0]:
            continue
        for l in pg["text"].splitlines():
            l = " ".join(l.split())
            if not l or re.fullmatch(r"[\dA-Z]?\d*", l):
                continue
            starts = re.match(r"[^,.:]{1,45}, ", l) and not re.match(r"Lett[.:]", l)
            if entries and (not starts or not re.search(r"[.!?)]$", entries[-1])):
                entries[-1] += " " + l
            else:
                entries.append(l)
    for e in entries:
        e = re.split(r"\s*Lett[.:]", e)[0]
        m = re.match(r"(.+?), (.+?)\.?$", e)
        if not m:
            continue
        srd, ita = m.group(1).strip(), m.group(2).strip()
        srd = re.sub(r", -[a-z]+$", "", srd)               # "abbistu, -a"
        if srd.startswith("-") or re.search(r"\d", srd + ita):
            continue
        ita = re.sub(r"^(-[a-z]+|’\w+), ", "", ita)          # feminine ending or mutated form
        srd = re.sub(r"\((\w)\)$", "", srd)                  # "pore(s)"
        yield srd, ita


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    gl = (("srd", a, "ita", b, "", 0, "canu-glossariu") for a, b in glossary())
    write(D, list(rows()) + list(gl))
