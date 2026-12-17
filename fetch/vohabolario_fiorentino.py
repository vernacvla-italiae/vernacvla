"""Vohabolario del Vernaholo Fiorentino e del Dialetto Toscano di ieri e di oggi (Stefano Rosi Galli, with Matteo
Paterno, 2nd ed., 2008): the examples and the short definitions of its 900 entries -> comuni/vohabolario-fiorentino
(lang cit).

    python fetch/vohabolario_fiorentino.py [<data>] [--download]

An entry is a paragraph opening with the headword or saying in capitals and a colon, then its Italian meaning and
examples in quotes, each followed by its Italian after a comma ("ABBADARE: Fare attenzione. “Abbadaci tu caschi!”,
Stai attento che cadi!"). Two kinds of pairs are taken from the OCR of the Internet Archive (djvu text):
(i) every example in quotes followed by a comma and its Italian, up to the end of the sentence or the next quote
(group "esempio"), when the Italian opens with a capital (else it is a comment); (ii) the headword with the first sentence of its definition when that sentence is short (at most
6 words), is not an explanation ("Persona...", "Quando...", "Si dice...", "Riferito..."), and the entry has a single
sense (group "voce"); the capitals of the headword are lowered, "Lett." is dropped. Page headers and page numbers
are removed first. The Italian of the definitions is often a looser equivalent, so clean=0.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/vohabolariofiorentino/vohabolariofiorentino_djvu.txt"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "vohabolario-fiorentino"
RAW = D / "raw" / "vohabolariofiorentino_djvu.txt.gz"
HEAD = re.compile(r"^([A-ZÀ-ÜÈÉÒÓÌÙ’‘'][A-ZÀ-ÜÈÉÒÓÌÙ’‘'0-9 !?.,/()\-…]{1,90}?):\s+(.*)$")
EXPL = re.compile(r"^(?:Persona|Quando|Si dice|Si usa|Riferito|Detto|Di |Del |Della |Dello |Espressione|Modo|Con quest|"
                  r"Così|E come|È come|Usato|Lo si|La si|Indica|Termine|Parola|Ved\.|Cfr\.|Proverbio|Esclamazione|"
                  r"Frase|Antico|Nome|Tipico|Tipo|Sorta|Specie|Gioco|Giuoco|Chi |Colui|Colei|Uno che|Una che|"
                  r"Particolare|Variante|Forma|Sinonimo|Abbreviazione|Diminutivo|Accrescitivo|Dispregiativo|In |Il |La |"
                  r"Lo |Gli |Le |I |Un |Una |Uno |È |E' |Argomento|Detto)")


def entries(text):
    out, cur = [], None
    for l in text.splitlines():
        s = l.strip()
        if not s or s.startswith("#") or re.fullmatch(r"\S{0,4}\s*\d{1,3}\s*\S{0,4}", s):
            continue
        m = HEAD.match(s)
        if m and not m[1].islower():
            cur = [m[1], m[2]]
            out.append(cur)
        elif cur:
            cur[1] += " " + s
    for h, t in out:
        t = re.sub(r"(\w)[-‐¬]\s+(\w)", r"\1\2", t)
        yield " ".join(h.split()), " ".join(t.split())


def lower(h):
    h = h.lower()
    return h[0].upper() + h[1:] if h else h


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))
    rows = []
    for h, t in entries(gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")):
        for q, it in re.findall(r"“([^”“]{2,160})”\s*,\s*([^“”]{2,200}?)(?=\s*(?:“|Ved\.|Cfr\.|$|(?<=[.!?])\s))", t):
            it = re.sub(r"\s*(?:Ved|Cfr)\.?$", "", it).strip(" ,;")
            if q and it[:1].isupper() and not re.search(r"Lett\.|Ved\.", q):
                rows.append(("cit", q.strip(), "it", it, "", 0, "esempio"))
        if re.match(r"\s*(?:1\)|I\))", t):
            continue                                       # several senses
        first = re.split(r"(?<=[.!?])\s", t.split("“")[0], maxsplit=1)[0].strip()
        first = re.sub(r"^(?:Lett\.|Ossia)\s*", "", first).strip(" .")
        if first and len(first.split()) <= 6 and not EXPL.match(first) and "..." not in h:
            rows.append(("cit", lower(h).rstrip(" !").strip(), "it", first, "", 0, "voce"))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
