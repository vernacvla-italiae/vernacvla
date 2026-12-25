"""Nardo's versions of the Ugolino episode (Inferno XXXIII 1-90) in four Venetan dialects (1869), each tercet of
Dante with its rendering in the dialect of Chioggia, of Burano, of the Paduan countryside and of Venice, plus
the free Venetian version of Federico Fedrigo printed after them.

    python fetch/nardo_ugolino.py <data> [--download]

Source: G. D. Nardo, Considerazioni filologiche sull'importanza dello studio comparativo dei dialetti rustici e
sulla riuscita di alcuni saggi di versione in essi del canto XXXIII dell'Inferno (Venezia, Antonelli, 1869),
scan of the Biblioteca di Maldura (Padova) on the Internet Archive. The OCR of the scan is unusable (Nardo marks
closed and open vowels with macrons and breves), so the dialect lines were transcribed by hand from the page
images into raw/versioni.txt and raw/fedrigo.txt, with Nardo's errata applied, the vowel marks and the footnote
calls dropped. The Italian is Dante's tercet in the Petrocchi text of it.wikisource (--download fetches it into
raw/dante.txt.gz), not the 1869 text Nardo prints above each tercet. Tercets are rendered one by one (the
rustic Paduan stops after tercet 25; Fedrigo's version keeps Dante's tercet count only in tercets 1-14 and
23-25, and Nardo's adjustment of it gives 15-22). clean=0, group = nardo-<dialect>-t<tercet>.
"""
import gzip, re, sys, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "nardo-ugolino"
RAW = D / "raw"
DANTE = "Divina_Commedia/Inferno/Canto_XXXIII"
NAMES = {"C": "chioggiotto", "B": "buranello", "P": "padovano-rustico", "V": "veneziano", "F": "fedrigo"}

if "--download" in sys.argv:
    url = "https://it.wikisource.org/w/index.php?" + urllib.parse.urlencode({"title": DANTE, "action": "raw"})
    text = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")
    with gzip.open(RAW / "dante.txt.gz", "wt", encoding="utf-8") as f:
        f.write(text)

w = gzip.open(RAW / "dante.txt.gz", "rt", encoding="utf-8").read()
w = re.search(r"<poem>(.*?)</poem>", w, re.S).group(1)
w = re.sub(r"\{\{§\|[^|{}]*\|", "", w).replace("}}", "\x00")        # {{§|label|text}} keeps text
w = re.sub(r"\{\{r\|\d+\x00", "", w).replace("\x00", "")
dante = [l.strip() for l in w.split("\n") if l.strip()]
tercet = {k + 1: " ".join(dante[3 * k:3 * k + 3]) for k in range(30)}
tercet = {k: re.sub(r"([?!])[.,;:]", r"\1", re.sub(r'[“”"«»]', "", v)).strip() for k, v in tercet.items()}

rows, n = [], None
for name in ("versioni.txt", "fedrigo.txt"):
    for line in open(RAW / name, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"(\d+)(?:\s+([CBPVF]):\s*(.*))?$", line) or re.match(r"()([CBPVF]):\s*(.*)$", line)
        if m.group(1):
            n = int(m.group(1))
        if m.group(2):
            text = re.sub(r"\s*/\s*", " ", m.group(3)).strip()
            rows.append(("vec", text, "it", tercet[n], "", 0, f"nardo-{NAMES[m.group(2)]}-t{n}"))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")
