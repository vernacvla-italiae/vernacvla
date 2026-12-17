"""Phrases of Gerhard Rohlfs, Supplemento ai vocabolari siciliani (München, Bayerische Akademie der Wissenschaften,
Abhandlungen N.F. 78, 1977), distributed by the BAdW as PDF under CC BY, from the text layer of the PDF, with the
parser of the Calabrian and Salentine volumes (rohlfs_badw.py): a dialect form is followed by the siglum of its
place in parentheses and then by its Italian rendering ("mi spinna u cori (R r) ho un forte desiderio").

    python fetch/rohlfs_sicilia.py <data> [--download]

The siglum is a province letter (A Agrigento, C Caltanissetta, E Enna, K Catania, M Messina, P Palermo, R Ragusa,
S Siracusa, T Trapani) with the place, or a source (Traina, Biundi, Pitrè, Vinci ...). The Gallo-Italic places
(Aidone, Nicosia, Sperlinga, Piazza Armerina: E a, n, s, p; Novara, San Fratello, Francavilla: M no, sf, fv) and the
Calabrian forms (CZ, RC) are left out. The volume is a lexicon of single words, so few phrases come out; the OCR
has errors: clean=0, group = siglum.
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rohlfs_badw as R  # noqa: E402
from _tsvout import write  # noqa: E402

ID = "003584244"
FOLDER = "siciliano/rohlfs-sicilia"
PROV = set("ACEKMPRST")
GALLO = {("E", "a"), ("E", "n"), ("E", "s"), ("E", "p"), ("M", "no"), ("M", "sf"), ("M", "fv")}
OCR_JUNK = {"u suit m'appraga", "d è bizineéi", "ovu atìhamatu",   # misread forms, and a Sicilian
            "sidd'aju tempu"}                                      # rendering of another form
SOURCES = {"Traina", "Biundi", "Pitré", "Pitrè", "Vinci", "Mortillaro", "Pasqualino", "Nicotra", "AIS"}


def lang_of(sig, volume=None, greek=False):
    sig = sig.strip()
    if sig in SOURCES:
        return "scn"
    groups = re.findall(r"([A-Z][a-z]?)\s?([^A-Z]*)", sig)
    if not groups or any(g not in PROV for g, _ in groups):
        return None
    for g, ps in groups:
        places = [p for p in re.split(r"[\s,]+", ps.strip()) if p]
        if not places or any((g, p) in GALLO for p in places):
            return None
    return "scn"


R.lang_of = lang_of
data = R.DATA
if "--download" in sys.argv:
    R.download(FOLDER, [ID])
rows = []
for lang, d, it, sig in R.pairs("sicilia", os.path.join(data, FOLDER, "raw", ID + ".txt.gz")):
    if re.search(r"\b(?:id|f|m|pl|sg|av|ag)\b\.?(?:\s|$)", it) or len(it.split()) > 12 or "?" in d:
        continue
    if it.split()[0] == d.split()[0] or any(re.fullmatch(r"[^aeiouàèìòùáéíóú'-]{3,}", w) for w in d.split()):
        continue                                       # a second dialect form read as the rendering; OCR junk
    if d in OCR_JUNK:
        continue
    rows.append((lang, d, "it", it, "", 0, f"{ID}:{sig}"))
write(os.path.join(data, FOLDER), rows)
