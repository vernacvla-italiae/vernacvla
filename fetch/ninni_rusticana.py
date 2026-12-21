"""Entries of Alessandro Pericle Ninni, Materiali per un vocabolario della lingua rusticana del contado di Treviso
(Venezia, 1891, public domain; the author died in 1892), from the OCR of the scan on the Internet Archive
(identifier ninni-materiali-per-un-vocabolario-della-lingua-rusticana).

    python fetch/ninni_rusticana.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is a paragraph "Headword —
Italian ..." ("Crossò — Uncinetto da lavoro.", "Traessa — Grembiule."). Two kinds of pair are kept: (i) the
headword with the first Italian equivalent, i.e. what comes before the first full stop, comma, semicolon, colon
or parenthesis, when it is one to four words starting with a capital and none of them ends in a consonant or
holds a letter foreign to Italian (which drops the Latin names of plants and animals the OCR mangles); entries
that open with a cross-reference or a description ("V. ...", "T. bot.", "Lo stesso che", "Dicesi ...") give no
pair; (ii) the dialect phrases
quoted in the entries with the Italian translation that follows them ("« Recia fina » Udito fino", "« Esser un
talpòn » Essere uno sciocco"), when the translation is not a description ("Dicesi ...", "Qui significa ...")
and has at most twelve words. The book's proverbs and songs, which are not translated, are not read. The OCR
leaves errors in about 1 pair in 10 ("E1" for "El", "Gnissnn"): clean=0. group = first letter of the headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "ninni-materiali-per-un-vocabolario-della-lingua-rusticana"
NAME = "NinniMaterialiPerUnVocabolarioDellaLinguaRusticana_djvu.txt"
D = data_dir() / "veneto" / "ninni-rusticana"
RAW = D / "raw" / f"{NAME}.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{NAME}"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

LOW = "a-zàèéìòóùâêîôû'’"
ENTRY = re.compile(rf"^([A-Z][{LOW}]+(?: [{LOW}]+){{0,3}})\s*[—–-]\s+(.+)$")
NOGLOSS = re.compile(r"(V\.|T\.|Lo stesso|Abbrev|Voce|Dicesi|Detto|Vedi|Così|Si dice|Term|Usasi|Usato|Quel|Queir|Mettendo)")
DESCR = re.compile(r"(Dicesi|Diccsi|Qui |Quell|Detto|Si dice|Vale|Modo|Così|Lo stesso|V\.)")
PHRASE = re.compile(r"[«*]\s*([^»*]{3,80}?)\s*[»*]\s*,?\s*([A-Z][^«».;:—]{2,100})")


def lower1(s):
    return s[0].lower() + s[1:] if not s[1:2].isupper() else s


text = gzip.open(RAW, "rt", encoding="utf-8").read()
text = re.sub(r"(\w)[-¬]\s*\n\s*(?:Digitized by Google\s*)?(\w)", r"\1\2", text)
rows = []
for para in re.split(r"\n\s*\n", text):
    m = ENTRY.match(" ".join(para.split()))
    if not m:
        continue
    head, rest = m.groups()
    group = head[0].lower()
    if not NOGLOSS.match(rest) and not rest.startswith(("«", "*", '"')):
        gloss = re.split(r"[.;,:(]| — ", rest)[0].strip()
        if (re.fullmatch(r"[A-Z][a-zàèéìòù' ]{1,40}", gloss) and len(gloss.split()) <= 4
                and not re.search(r"[kwxyjìí]|[smbdtgcpfv]\b", gloss.lower())):
            rows.append(("vec", lower1(head), "it", lower1(gloss), "", 0, group))
    for q in PHRASE.finditer(rest):
        vec, ita = q.group(1).strip(), q.group(2).strip(" ,-—")
        if len(vec.split()) < 2 or DESCR.match(ita) or len(ita.split()) > 12 or not re.search(r"[a-z]", vec):
            continue
        rows.append(("vec", vec, "it", ita, "", 0, group))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")
