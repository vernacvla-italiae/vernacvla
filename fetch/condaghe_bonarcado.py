"""The Condaghe di Santa Maria di Bonarcado (registers of the Camaldolese abbey of Bonarcado, 12th-13th
century, old Sardinian of Arborea), each sentence with the facing Italian translation of Maurizio
Virdis, from the PDF with text of the Ilisso edition (Bibliotheca sarda 88, Nuoro, 2003) that the
Regione Sardegna published on SardegnaCultura.

    python fetch/condaghe_bonarcado.py <data> [--download]

The edition prints the text on the left page and the translation on the right page, and numbers the
sentences of each register entry on both sides ("(1)Ego priore Benedictu de Bonorcanto fatio
recordacionem ..." / "(1)Io priore Benedetto de Bonarcado faccio memoria ..."), so the pairs follow
the numbering (entries where one side lost a number are left out): the two halves of each PDF page
are read apart, the entries are counted where the numbering starts again from (1), and a sentence is
paired with the Italian of the same entry and number. Folio marks ("|| [c. 9v]"), the margin letters
of the first entry and the translator's glosses in square brackets are removed; sentences in Latin
(the first entry, entry 17 and the Latin formulas inside others) are dropped. Old Sardinian, not the
modern language: clean=0, group = condaghe-<entry>.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "condaghe-bonarcado")
RAW = os.path.join(D, "raw", "bonarcado.txt.gz")
URL = ("https://web.archive.org/web/20151003153355id_/"
       "http://www.sardegnacultura.it/documenti/7_4_20060330172220.pdf")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
FIRST = 31          # PDF page where the text starts (entry 1)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "b.pdf")
        req = urllib.request.Request(URL, headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True,
                                                             text=True).stdout).group(1))
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p in range(FIRST, n + 1):
                for side, x in (("L", 0), ("R", 340)):
                    t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-x", str(x), "-y", "0",
                                        "-W", "341", "-H", "474", pdf, "-"], capture_output=True,
                                       text=True).stdout
                    out.write(f"@@PAGE {p} {side}\n{t}\n")

NOTES = re.compile(r"^\d+\.\s+\d+\.\d+\s")                  # "19. 19.1 ..." notes to the text
SENT = re.compile(r"\((\d+)\)")
WORD = re.compile(r"[^\W\d_]+")
LATIN = set("quod autem sunt vel eius nisi ab ad omnibus omnium meorum ut sed atque quam tam hoc hec "
            "ipsi illud illorum suis fratribus ecclesie habeat tali sit esse enim pro remedio anime mee "
            "omni tempore quamdiu nunc ego et cum in".split())
STRONG = set("quod autem sunt vel eius nisi ab ad omnibus omnium meorum ut sed atque quam tam hoc hec "
             "illud illorum suis fratribus ecclesie habeat sit esse enim anime mee quamdiu nunc quis quia "
             "nostri dixerit fiat".split())


def streams():
    side, pages = None, {"L": [], "R": []}
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for l in f:
            m = re.match(r"@@PAGE (\d+) ([LR])", l)
            if m:
                side = m.group(2)
                pages[side].append([])
                continue
            pages[side][-1].append(l.rstrip("\n"))
    out = {}
    for s, pp in pages.items():
        lines = []
        for page in pp:
            if any(NOTES.match(l) for l in page):
                break
            for l in page:
                l = l.strip()
                if not l or l.isupper() and "(" not in l or re.fullmatch(r"\d+", l):
                    continue                                   # running head, entry and page numbers
                if l.startswith("IL CONDAGHE DI SANTA MARIA"):
                    continue
                lines.append(l)
        text = ""
        for l in lines:                                        # undo the hyphenation of line ends
            if text.endswith("-") and l[:1].islower():
                text = text[:-1] + l
            else:
                text += " " + l
        out[s] = text
    return out["L"], out["R"]


def units(text):
    """[(entry, number, sentence)] in order, the entry counted at each restart from (1)."""
    parts = SENT.split(text)
    res, entry, last = [], 0, None
    for i in range(1, len(parts) - 1, 2):
        n = int(parts[i])
        if n == 1 or last is None or n <= last and n < 3:
            entry += 1
        elif n != last + 1:
            continue
        last = n
        res.append((entry, n, parts[i + 1]))
    return res


def tidy(s, ita=False):
    s = re.sub(r"\|\|\s*(\[c\.[^\]]*\])?", " ", s)
    s = re.sub(r"\[…+\]|\[\.\.\.+\]", " ", s)
    if ita:
        s = re.sub(r"\s*\[[^\]]*\]", "", s)                  # translator's glosses
    s = re.sub(r"(?<=[a-zà-ú,.;:])\d{1,3}(?=[\s,.;:]|$)", "", s)   # footnote calls
    s = re.sub(r"\s[a-e]$", "", s.strip())                   # margin letter before the next number
    s = re.sub(r"(?<=\s)[bcd]\s", "", s)                     # and inside the line
    s = re.sub(r"[\[\]]", "", s)
    s = re.sub(r"\s+([,;:.])", r"\1", " ".join(s.split()))
    return s.strip(" ,;:")


def latin(s):
    ws = [w.lower() for w in WORD.findall(s)]
    strong = sum(w in STRONG for w in ws)
    return strong >= 2 or (ws and strong / len(ws) > 0.08)


def rows():
    left, right = streams()
    ua, ub = units(left), units(right)
    ita = {(e, n): t for e, n, t in ub}
    na, nb = {}, {}
    for e, _, _ in ua:
        na[e] = na.get(e, 0) + 1
    for e, _, _ in ub:
        nb[e] = nb.get(e, 0) + 1
    if len(ua) != len(ub):
        print(f"warning: {len(ua)} sentences on the left, {len(ub)} on the right", file=sys.stderr)
    for e, n, t in ua:
        if (e, n) not in ita or na[e] != nb.get(e):        # a number lost on one side
            continue
        srd, it = tidy(t), tidy(ita[(e, n)], ita=True)
        if latin(srd) or len(WORD.findall(srd)) < 3:
            continue
        yield "srd", srd, "ita", it, "", 0, f"condaghe-{e}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
