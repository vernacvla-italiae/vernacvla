"""Phrases of Il tesoro linguistico delle isole germaniche in Italia / Wortschatz aus den deutschen
Sprachinseln in Italien (Comitato unitario delle isole linguistiche storiche germaniche in Italia; working
group Ingeborg Geyer, Marco Angster, Marcella Benedetti, Luis Thomas Prader), from the text layer of the
PDF (research use only, not redistributed; permission to be requested from the Comitato).

    python fetch/tesoro_isole_germaniche.py <data> [--download]

The second part of the book gives sentences in Italian, in the 12 German-island varieties and in German,
one variety a line under its code ("ITA Ho fatto cadere la scodella: che sbadato!", "C13 I han galat
valjan de schuzzal; ba gamekat!", "MOC I hòn gamòcht vòlln s schissl: abia entschloven as i pin!",
"DEU Ich habe die Schüssel fallen lassen: wie ungeschickt!"); a line without a code continues the one
above. The varieties of this project are taken: Cimbrian of the Sette Comuni and Cansiglio (C7C), of
the Tredici Comuni (C13) and of Lusérn (Clu), all filed as cim, and Mòcheno (MOC, mhn), each paired with
the Italian and with the German. The word tables of the first part (12 columns across two pages, with
cells on several lines) are not taken. clean=0; group = line of the ITA sentence.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "tesoro-isole-germaniche")
RAW = os.path.join(D, "raw", "wortschatzbuch.txt.gz")
URL = "https://www.isolelinguistiche.it/wp-content/uploads/2025/07/Wortschatzbuch-als-PDF.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:            # keep only the text layer, gzipped (the PDF is 16 MB)
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(pdf)
        t.flush()
        txt = subprocess.run(["pdftotext", "-layout", t.name, "-"], capture_output=True, check=True).stdout
    with gzip.open(RAW, "wb") as f:
        f.write(txt)

CODES = "ITA GRE ISS ALA RIM FOR C7C C13 Clu MOC SAP SAU TIM DEU".split()
TAKE = {"C7C": "cim", "C13": "cim", "Clu": "cim", "MOC": "mhn"}
LINE = re.compile(r"^\s*(" + "|".join(CODES) + r")\s+(\S.*)$")


def blocks(lines):
    """A block runs from its ITA line to the blank line after DEU; it is yielded only then, so that the
    second line of a long German sentence ("... auch Orangen kaufst: Wir" / "haben kein Obst zu Hause.")
    is joined like the other varieties' continuation lines."""
    cur, start = None, 0
    for n, l in enumerate(lines):
        l = re.sub(r"\s{6,}\d+\s*$", "", l)     # page number at the end of a DEU line
        l = re.sub(r"^\d{1,3}\s{4,}(?=\S)", "", l)  # or at the start of its continuation
        m = LINE.match(l)
        if m and not re.search(r"\s{3,}(?:" + "|".join(CODES) + r")\b", m.group(2)) \
                and not re.match(r"(?:Italiano|Deutsch)\s*/", m.group(2)) and "  " not in m.group(2).strip()[:1]:
            code, text = m.groups()
            if code == "ITA":
                if cur is not None and "DEU" in cur:
                    yield start, cur
                cur, start = {}, n + 1
            if cur is not None:
                cur[code] = text.strip()
                last = code
            continue
        if cur is not None and l.strip() and not re.fullmatch(r"\s*\d+\s*", l):
            if cur.get("DEU") and last == "DEU" and n > 0 and LINE.match(lines[n - 1]) is None:
                continue
            if last in cur:
                cur[last] += " " + l.strip()
        if cur is not None and "DEU" in cur and not l.strip():
            yield start, cur
            cur = None
    if cur is not None and "DEU" in cur:
        yield start, cur


def clean(s):
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"(\w)[-–]\s(\w)", r"\1\2", s)


def pairs():
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        lines = f.read().replace("\f", "\n").split("\n")
    seen = set()
    for start, b in blocks(lines):
        if "ITA" not in b or "DEU" not in b or start in seen:
            continue
        seen.add(start)
        for code, lang in TAKE.items():
            if code in b:
                t = clean(b[code])
                yield [lang, t, "it", clean(b["ITA"]), "", "0", f"{code}:{start}"]
                yield [lang, t, "de", clean(b["DEU"]), "", "0", f"{code}:{start}"]


if __name__ == "__main__":
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
