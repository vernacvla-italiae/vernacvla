"""The regulation of the Region Friuli Venezia Giulia on the regional list (Albo, Liste regjonâl) of the bodies of
the Friulian linguistic minority and on the grants for the Friulian language (DPReg 9 March 2022, n. 050/Pres.,
implementing LR 29/2007, art. 23 c. 2 bis and art. 24 c. 7 and 10), in the Friulian version and in the Italian one,
the two PDFs of the page "Comunità linguistiche regionali" of regione.fvg.it; public act (art. 5 L. 633/1941).

    python fetch/regolament_liste_fur.py <data> [--download]

--download fetches the two PDFs (two requests) into raw/. The text is read with pdftotext (poppler); the table of
contents is skipped (the body starts at the second "Art. 1"), and each article is split into its numbered
paragraphs ("1. ", "2. ") and their lettered items ("a) "); a unit is paired with the unit of the same article,
paragraph and letter, and the article headings with each other (the headings of titles, chapters and sections
that follow a unit are cut off). The annexes after the last article are left out.
group = article; clean=1 (an official translation, paragraph by paragraph).
"""
import re, subprocess, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = ("https://www.regione.fvg.it/rafvg/export/sites/default/RAFVG/cultura-sport/patrimonio-culturale/"
        "comunita-linguistiche/FOGLIA3/allegati/")
FILES = {"fur": "Regolamento_FUR_-_DEF.pdf", "it": "Regolamento_minoranza_friulana.pdf"}
D = data_dir() / "friulano" / "regolament-liste-regjonal"
RAW = D / "raw"

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for fn in FILES.values():
        r = urllib.request.Request(BASE + fn, headers=UA)
        (RAW / fn).write_bytes(urllib.request.urlopen(r, timeout=120).read())
        time.sleep(1)

ART = re.compile(r"^Art\. (\d+(?: ?bis| ?ter)?)\s+(.*)$")
PAR = re.compile(r"^(\d+(?: ?bis| ?ter)?)\. +(?=\S)")
LET = re.compile(r"^([a-z](?: ?bis)?)\) +")
HEAD = re.compile(r"\s+(Titul|Titolo|Cjapitul|Capo|Sezion|Sezione) [IVXL]+\b.*$")   # a part heading after the last unit
END = re.compile(r"^(Allegat|Annes|ALLEGAT|ANNES)")


def units(fn):
    lines = subprocess.run(["pdftotext", str(RAW / fn), "-"], capture_output=True, text=True).stdout.split("\n")
    lines = [l.strip() for l in lines]
    starts = [k for k, l in enumerate(lines) if re.match(r"^Art\. 1\s", l)]
    lines = lines[starts[1]:] if len(starts) > 1 else lines
    out, art, key = {}, None, None
    for l in lines:
        if not l or re.fullmatch(r"\d+", l):              # blank lines and page numbers
            continue
        if END.match(l):
            break
        m = ART.match(l)
        if m:
            art = m[1].replace(" ", "")
            key = (art, "title", "")
            out[key] = m[2]
            continue
        if art is None:
            continue
        m = PAR.match(l)
        if m and int(re.match(r"\d+", m[1])[0]) <= 40:
            key = (art, m[1].replace(" ", ""), "")
            out[key] = l[m.end():]
            continue
        m = LET.match(l)
        if m and key and key[1] != "title":
            key = (art, key[1], m[1].replace(" ", ""))
            out[key] = l[m.end():]
            continue
        if key and key[1] != "title":
            out[key] = (out[key] + " " + l) if not out[key].endswith("-") else out[key][:-1] + l
        elif key:                                         # a heading that wraps
            out[key] += " " + l
    return {k: HEAD.sub("", v) for k, v in out.items()}


fur, it = units(FILES["fur"]), units(FILES["it"])
CUT = re.compile(r"\b(al|dal|tal|del|di|de|a|e|ai|dai)$")   # a unit cut by a line that reads like a paragraph number
rows = [("fur", fur[k], "it", it[k], "", 1, "art" + k[0]) for k in fur
        if k in it and not CUT.search(fur[k]) and not CUT.search(it[k])]
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv", f"({len(fur)} fur units, {len(it)} it units)")
