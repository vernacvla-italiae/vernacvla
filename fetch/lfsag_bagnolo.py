"""The word list of the speech archive of Bagnolo Piemonte of the Laboratorio di Fonetica Sperimentale "Arturo Genre"
(LFSAG, University of Turin; recorded in 2007 for E. Piccato's thesis "La parlata di Bagnolo Piemonte"), each
Piedmontese form with the Italian gloss in capitals that the page prints after it -> piemontese/lfsag-bagnolo.

    python fetch/lfsag_bagnolo.py [<data>] [--download]

The page (www.lfsag.unito.it/ark/bagnolo.html) lists 140 numbered items of a questionnaire on segmental features,
"N form (GLOSS)": 139 words ("bardéla (BRETELLA)", "daozìn (VICINO)") and one sentence. The gloss is lowered, and
a form whose gloss is not a plain Italian word or phrase is left out. pms, clean=0, group = item number.
Licence: the archive's data are "concessi sotto Licenza Creative Commons NC", for research and cultural use, with
the source named.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.lfsag.unito.it/ark/bagnolo.html"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "piemontese" / "lfsag-bagnolo"
RAW = D / "raw" / "bagnolo.html.gz"
ITEM = re.compile(r"(?:^|\s)(\d{1,3}) ([^()\d]+?) \(([A-ZÀ-ÜÈÉ'’ ,]+)\)")


def rows():
    h = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    t = " ".join(html.unescape(re.sub(r"(?s)<script.*?</script>|<[^>]+>", " ", h)).split())
    t = t[t.find("Cliccare sul numero"):]
    seen = set()
    for n, form, gloss in ITEM.findall(t):
        form, gloss = form.strip(), gloss.strip().lower().replace("’", "'")
        if n in seen or not form or not re.fullmatch(r"[a-zà-ù' ,]+", gloss):
            continue
        seen.add(n)
        yield "pms", form, "it", gloss, "", 0, f"bagnolo-{n}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers=UA)
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
        time.sleep(1)
    print(write(D, rows()))
