"""Le nostre parole / Unsere Wörter (ed. Umberto Patuzzi, Comitato unitario delle isole linguistiche
storiche germaniche in Italia, 2025): the school booklets of Mòcheno (Valle del Fersina), Cimbrian of
Lusérn, of the Tredici Comuni and of the Sette Comuni, each a small Italian - local language - German
dictionary with phrases, proverbs, a song and two tales (research use only, not redistributed;
permission to be requested from the Comitato, to be removed if refused).

    python fetch/nostre_parole.py <data> [--download]

From the text layer of the PDFs (pdftotext -layout): (i) the word lists, rows of three columns
("bosco   dar balt   Wald"), each local form paired with the Italian and with the German; (ii) the
phrases and proverbs, an Italian line or lines followed by the local version indented under it
("Quando il gatto manca, i topi ballano." / "Balda di khatz velt, di maüs tåntzan."; at most 12 columns
further in, not the other column of a two-column page); (iii) the songs,
two columns Italian and local (rows between the "Canzone" heading and the end of its page); (iv) the two tales (Cappuccetto rosso, Il pastorello e il lupo),
printed whole in the local language, then in Italian ("Una fiaba") and in German ("Ein Märchen"),
aligned by sentence (Gale-Church); each text runs to the end of its page, since the second tale
follows the German of the first. The comparison of the Germanic languages at the end of the booklet
is left out. The text layer drops the capitals of the small-caps font ("luserna", "tezze"), so many
words are lowercase. Mòcheno is mhn; the three Cimbrian varieties are filed as cim (Sette and Tredici
Comuni as in cimbro/pasqualigo-sette-comuni). clean=0; group = booklet:section.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import gale_church  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "nostre-parole")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.isolelinguistiche.it/wp-content/uploads/2025/07/Le-Nostre-Parole-{}.pdf"
BOOKS = {"06-Fersina": "mhn", "07-Luserna": "cim", "08-13comuni": "cim", "09-7comuni": "cim"}


def raw(b):
    return os.path.join(D, "raw", f"{b}.txt.gz")


if "--download" in sys.argv:            # keep only the text layer, gzipped (the PDFs are 20 MB each)
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for b in BOOKS:
        pdf = urllib.request.urlopen(urllib.request.Request(URL.format(b), headers=UA), timeout=300).read()
        with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
            t.write(pdf)
            t.flush()
            txt = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, check=True).stdout
        with gzip.open(raw(b), "wb") as f:
            f.write(txt)

GAP = re.compile(r"\s{3,}")
END = re.compile(r"[.!?…»”\"]$")


def indent(l):
    return len(l) - len(l.lstrip())


def cells(l):
    return [c.strip() for c in GAP.split(l.strip()) if c.strip()]


def tables(lines, lang, b):
    song = False
    for l in lines:
        c = cells(l)
        if l.startswith("Canzone"):
            song = True
            continue
        if song and (re.fullmatch(r"\s*\d+\s*", l) or l.startswith("Esercizio")):
            song = False
        if re.search(r"\bp\.\s*\d+\s*$", l) or any(x in ("-", "…", "...") for x in c):
            continue
        if len(c) == 3 and not END.search(c[2]) and not re.search(r"\d", l):
            yield [lang, c[1], "it", c[0], "", "0", f"{b}:lista"]
            yield [lang, c[1], "de", c[2], "", "0", f"{b}:lista"]
        elif song and len(c) == 2 and len(c[0].split()) >= 2 and len(c[1].split()) >= 2:
            yield [lang, c[1], "it", c[0], "", "0", f"{b}:canzone"]


def phrases(lines, lang, b):
    n, i = len(lines), 0
    while i < n:
        l = lines[i]
        if not l.strip() or len(cells(l)) != 1:
            i += 1
            continue
        a, it, j = indent(l), [], i
        while j < n and lines[j].strip() and indent(lines[j]) == a and len(cells(lines[j])) == 1:
            it.append(lines[j].strip())
            j += 1
            if END.search(it[-1]):
                break
        loc = []
        while j < n and lines[j].strip() and a < indent(lines[j]) <= a + 12 and len(cells(lines[j])) == 1:
            loc.append(lines[j].strip())
            j += 1
            if END.search(loc[-1]):
                break
        if it and loc and END.search(it[-1]) and END.search(loc[-1]) and len(it) <= 3 and len(loc) <= 3:
            yield [lang, " ".join(loc), "it", " ".join(it), "", "0", f"{b}:frasi"]
            i = j
        else:
            i += 1


def sents(t):
    """Sentences, also before a lowercase word (the text layer lost the capitals)."""
    return [x for x in re.split(r"(?<=[.!?])[”\"]?\s+", t) if x.strip()]


def dehyph(ls):
    return re.sub(r"(\w)-\s(\w)", r"\1\2", " ".join(ls))


def tales(lines, lang, b):
    for k, l in enumerate(lines):
        if l.strip() != "Una fiaba":
            continue
        title = k - 1
        # the local text: the long lines before the Italian title (page numbers and blanks between)
        j, loc = title - 1, []
        while j > 0 and (not lines[j].strip() or re.fullmatch(r"\s*\d+\s*", lines[j])):
            j -= 1
        while j > 0 and lines[j].strip():        # one block (the second tale is in a narrow column)
            loc.insert(0, lines[j].strip())
            j -= 1
        # the Italian: the lines after "Una fiaba" up to the German title; the German after "Ein Märchen"
        j, it = k + 1, []
        while j < len(lines) and lines[j].strip() != "Ein Märchen":
            if len(lines[j].strip()) > 30:
                it.append(lines[j].strip())
            j += 1
        j, de = j + 1, []
        blanks = 0
        while j < len(lines) and blanks < 3:
            s = lines[j].strip()
            if re.fullmatch(r"\d+", s):        # end of page: the second tale follows
                break
            blanks = blanks + 1 if not s else 0
            if len(s) > 30:
                de.append(s)
            j += 1
        if loc and it and de:
            t = sents(dehyph(loc))
            for pivot, other in (("it", it), ("de", de)):
                for xa, xb, cost in gale_church(t, sents(dehyph(other))):
                    if xa and xb and len(xa) + len(xb) <= 3 and cost <= 4:
                        yield [lang, " ".join(xa), pivot, " ".join(xb), "", "0", f"{b}:fiaba{k}"]


def pairs():
    for b, lang in BOOKS.items():
        with gzip.open(raw(b), "rt", encoding="utf-8") as f:
            lines = f.read().replace("\f", "\n").split("\n")
        stop = max(i for i, l in enumerate(lines) if "comparate" in l.lower())   # the comparison tables
        head = [l for l in lines[:stop] if not re.search(r"\bp\.\s*\d+\s*$", l)]
        yield from tables(head, lang, b)
        yield from phrases(head, lang, b)
        yield from tales(lines, lang, b)


if __name__ == "__main__":
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
