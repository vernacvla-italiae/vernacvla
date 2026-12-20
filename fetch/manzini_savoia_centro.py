"""Sentences of Emilia-Romagna, Tuscany, the Marche, Umbria, Lazio and Corsica in the Manzini & Savoia (2005)
corpus, I dialetti italiani e romanci, as digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each
dialect example, in IPA, with the authors' Italian gloss.

    python fetch/manzini_savoia_centro.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of these regions.
Varieties by place: Emilia-Romagna, the province of Pesaro-Urbino (Gallo-Italic, as the Fano sources), the
Lunigiana (Filattiera, Lusignana, Mulazzo, Casola, Vedriano, Viano) and the upper Garfagnana (Sillano, Dalli,
Gorfigliano, Minucciano, Pieve San Lorenzo) eml; Corsica cos; the rest of Tuscany, the Marche, Umbria and Lazio
cit. Left out as of another variety or uncertain: Bonifacio (Ligurian), Massa, Carrara, Bedizzano and Colonnata
(transitional between Tuscan, Ligurian and Emilian). The eml examples go through the filters and the northern
spelling of manzini_savoia_ne.py (the subject clitic tag "ClS" of the gloss dropped, ü ö ë ä, sc(i), gn), with
/ʒ/ as sg; the cit and cos examples through those and the Italianate spelling of manzini_savoia_sud.py (chj and
ghj for the palatal stops, as in Corsican spelling, schwa kept as ə). clean=0, group = place and CSV row.
"""
import csv, gzip, io, re, sys, unicodedata, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
_argv, sys.argv = sys.argv, [a for a in sys.argv if a != "--download"]
import manzini_savoia_ne as ne  # noqa: E402  (their own --download must not run)
import manzini_savoia_sud as sud  # noqa: E402
sys.argv = _argv
from _tsvout import write  # noqa: E402

nw = ne.ms
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-centro"
RAW = D / "raw" / "ms_centro.csv.gz"
REGIONS = ("Emilia-Romagna", "Toscana", "Marche", "Umbria", "Lazio", "Corsica")
EML_TOSC = {"Filattiera (capoluogo)", "Lusignana (Filattiera)", "Mulazzo", "Casola in Lunigiana", "Vedriano", "Viano",
            "Sillano (Sillano Giuncugnano)", "Dalli (Sillano Giuncugnano)", "Gorfigliano (Minucciano)",
            "Minucciano (capoluogo)", "Pieve S.Lorenzo (Minucciano)"}
SKIP = {"Bonifacio", "Massa", "Carrara (capoluogo)", "Bedizzano (Carrara)", "Colonnata (Carrara)"}
nw.ZH["eml"] = "sg"
# glosses that keep the dialect clitic order, its double negation, its singular verb before a plural subject or
# its "cosa che" ("non lo mi portare", "non gli non la hanno", "dopo viene i bambini", "mangio cosa che mi danno")
LIT = re.compile(r"\b(?:lo|la|li|le|ne) (?:mi|ti|ci|vi|gli|si)\b|\bnon \w+ non\b|\bcosa che\b"
                 r"|\b(?:viene|dorme|arriva|parte|esce) (?:i|gli|le|quei|quegli|quelle|tanti|tante|due)\b")


def strip_marks(ipa):
    """Diacritics under a letter (voicing, tension, tongue root), which no spelling shows, are dropped."""
    return "".join(c for c in unicodedata.normalize("NFD", ipa) if unicodedata.category(c) != "Mn"
                   or c in "\u0300\u0303\u0308")


def lang_of(place, prov, reg):
    if reg == "Emilia-Romagna" or prov == "Pesaro-Urbino" or place in EML_TOSC:
        return "eml"
    return "cos" if reg == "Corsica" else "cit"


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, prov, reg = r["official_placename"].strip(), r["Provincia"], r["Regione"]
            if reg not in REGIONS or place in SKIP:
                continue
            lang = lang_of(place, prov, reg)
            ipa = unicodedata.normalize("NFC", strip_marks(r["text"].strip()))
            chap = r["chap"].split("\t")[0].strip()
            if lang == "eml":
                gloss = ne.CLS.sub("", r["gloss"]).strip()
                if any(chap == d or chap.startswith(d + ".") for d in nw.DROP) or nw.BAD_ITA.search(gloss) \
                        or nw.NEG.search(gloss) or ne.LIT.search(gloss) or LIT.search(gloss):
                    continue
                if not gloss or nw.BAD_GLOSS.search(gloss) or nw.BAD_TEXT.search(ipa) or any(c in nw.RARE for c in ipa):
                    continue
            else:
                gloss = r["gloss"].strip()
                if any(chap == d or chap.startswith(d + ".") for d in sud.DROP) or sud.BAD_ITA.search(gloss) \
                        or nw.NEG.search(gloss) or LIT.search(gloss):
                    continue
                if not gloss or sud.BAD_GLOSS.search(gloss) or sud.BAD_TEXT.search(ipa) or any(c in sud.RARE | nw.RARE for c in ipa):
                    continue
            n = len(ipa.replace("-", " ").split())
            if n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            text = nw.spell(ipa, lang) if lang == "eml" else sud.spell(ipa)
            yield lang, text, "it", gloss.rstrip(" .,;"), "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(nw.URL, headers={"User-Agent": nw.UA})
        data = urllib.request.urlopen(req, timeout=600).read().decode("utf-8")
        csv.field_size_limit(10 ** 9)
        rows = csv.reader(io.StringIO(data))
        head = next(rows)
        reg = head.index("Regione")
        with gzip.open(RAW, "wt", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(r for r in rows if len(r) > reg and r[reg] in REGIONS)
    else:
        write(D, pairs())
