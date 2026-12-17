"""Sentences of Campania, Abruzzo, Molise and Basilicata in the Manzini & Savoia (2005) corpus, I dialetti italiani
e romanci, as digitized by Mazzaggio, Binazzi et al. (Zenodo 19352290, v2.0): each dialect example, in IPA, with the
authors' Italian gloss.

    python fetch/manzini_savoia_centro_sud.py [<data>] [--download]

--download fetches the flat CSV of the whole corpus (42 MB) and keeps, gzipped, only the rows of the four regions.
Filters and spelling are those of manzini_savoia_sud.py (Puglia and Calabria), imported from it. Region gives the
code: Campania nap, Abruzzo abr, Molise mol, Basilicata luc (the Gallo-Italic Tito and Vaglio included, as Pignola
in lucano/rizza). clean=0, group = place and CSV row.
"""
import csv, gzip, io, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
_argv, sys.argv = sys.argv, [a for a in sys.argv if a != "--download"]
import manzini_savoia_sud as ms  # noqa: E402  (its own --download must not run)
sys.argv = _argv
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "comuni" / "manzini-savoia-centro-sud"
RAW = D / "raw" / "ms_campania_abruzzo_molise_basilicata.csv.gz"
LANG = {"Campania": "nap", "Abruzzo": "abr", "Molise": "mol", "Basilicata": "luc"}

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(ms.URL, headers={"User-Agent": ms.UA})
    data = urllib.request.urlopen(req, timeout=600).read().decode("utf-8")
    csv.field_size_limit(10 ** 9)
    rows = csv.reader(io.StringIO(data))
    head = next(rows)
    reg = head.index("Regione")
    with gzip.open(RAW, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(r for r in rows if len(r) > reg and r[reg] in LANG)


def pairs():
    csv.field_size_limit(10 ** 9)
    with gzip.open(RAW, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            place, reg = r["official_placename"], r["Regione"]
            ipa, gloss = r["text"].strip(), r["gloss"].strip()
            chap = r["chap"].split("\t")[0].strip()
            if reg not in LANG or any(chap == d or chap.startswith(d + ".") for d in ms.DROP) or ms.BAD_ITA.search(gloss):
                continue
            if not gloss or ms.BAD_GLOSS.search(gloss) or ms.BAD_TEXT.search(ipa):
                continue
            n = len(ipa.replace("-", " ").split())
            if any(c in ms.RARE for c in ipa) or n < 2 or len(gloss.split()) < 2 or n > len(gloss.split()) + 1:
                continue
            yield LANG[reg], ms.spell(ipa), "it", gloss.rstrip(" .,;"), "", 0, f"{place} #{r['']}"


if __name__ == "__main__":
    write(D, pairs())
