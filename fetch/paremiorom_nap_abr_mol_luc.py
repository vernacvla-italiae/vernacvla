"""Weather proverbs of Campania, Abruzzo and Basilicata in ParemioRom (Paremiologia romànica: refranys meteorològics
i territori, Secció de Filologia Romànica, Universitat de Barcelona), each with the Italian gloss of its sheet ->
comuni/paremiorom-nap-abr-mol-luc.

    python fetch/paremiorom_nap_abr_mol_luc.py <data> [--download]

As paremiorom_puglia_calabria.py, whose download and reading of the sheets this converter uses, for the ParemioRom
categories Campanian (nap), Abruzzese (abr) and Lucanian (luc); a sheet placed in Molise is mol. Sheets whose
comment says that the gloss is not a translation, and glosses that explain the sense, are left out; DROP lists the
paraphrases found on reading. clean=0; group = place. --download fetches the lists and the sheets (one request a
second) into raw/; it resumes where it stopped.
"""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
import paremiorom_puglia_calabria as P

P.CATS = {"campanian": "nap", "abruzzese": "abr", "lucanian": "luc"}
P.D = data_dir() / "comuni" / "paremiorom-nap-abr-mol-luc"
P.RAW = P.D / "raw" / "sheets.jsonl.gz"
NAMES = {"nap": "Campania", "abr": "Abruzzo", "luc": "Basilicata"}
DROP = ()      # start of the proverbs whose gloss tells the sense, not the words (checked by hand)


def lang_of(cat, where):
    return "mol" if re.search(r"\b(Molise|Campobasso|Isernia|Termoli|Agnone)\b", where) else P.CATS[cat]


def rows():
    """P.rows() with these categories: the same cleaning of the gloss, the region as place when none is given."""
    for l in P.gzip.open(P.RAW, "rt", encoding="utf-8"):
        r = P.json.loads(l)
        lines = r["lines"]
        try:
            dial = P.clean(lines[lines.index("Language or variety") - 1])
        except ValueError:
            continue
        comment = P.field(lines, "Comments") if "Comments" in lines else ""
        if P.BAD.search(comment):
            continue
        gloss = P.clean(P.CITE.sub("", P.field(lines, "Gloss")))
        if "(" not in dial:
            gloss = " ".join(re.sub(r"\([^()]*\)", "", gloss).split()).replace(" .", ".").replace(" ,", ",")
        gloss = re.sub(r"\.{2}$", ".", gloss)
        gloss = re.sub(r",?\s*\[sic\]", "", gloss)
        gloss = re.sub(r":\s*nel senso\b.*$", ".", gloss)
        gloss = re.sub(r"\.\s*\([^()]*\)\.?$", ".", gloss)
        if not re.search(r"[./;:]", dial):
            first = re.split(r"(?<!\bS)\.\s+(?=[A-Z])", gloss)
            gloss = first[0] + "." if len(first) > 1 else gloss
        if dial[:1] in "[]" or P.EXPLAINS.search(gloss) or (DROP and dial.startswith(DROP)):
            continue
        territory = P.field(lines, "Territory")
        if not gloss or not dial or "añade" in gloss:
            continue
        lang = lang_of(r["cat"], territory + " " + comment)
        place = territory.split(",")[0].strip()
        if place in ("Italy.", "") or place.startswith(("Campania", "Abruzz", "Basilicata")):
            place = NAMES[P.CATS[r["cat"]]]
        yield lang, dial, "it", gloss, "", 0, place


if __name__ == "__main__":
    if "--download" in sys.argv:
        P.download()
    write(P.D, rows())
