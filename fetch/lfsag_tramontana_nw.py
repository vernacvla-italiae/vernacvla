"""La tramontana e il sole in the dialects of Piedmont, Liguria, Lombardy, the Aosta Valley and in the Tabarchino of
Carloforte, from the speech archive "Tramontane" of the Laboratorio di Fonetica Sperimentale "Arturo Genre" (LFSAG,
University of Turin), each written version aligned by sentences with the Italian text the speaker translated
-> comuni/lfsag-tramontana-nw.

    python fetch/lfsag_tramontana_nw.py [<data>] [--download]

As lfsag_tramontana.py, whose reader and aligner this converter uses. The archive files every version of Piedmont
under "Piemontese", "Basso piemontese" or "Ligure", so the language is set here by place: the Occitan valleys
(Bellino in Val Varaita, Prali in Val Germanasca, Exilles in the upper Susa valley) are oci_alp, Cogne, Introd and
Valpelline frp, the Oltregiogo (Capanne di Marcarolo, Roccaforte Ligure), Briga Alta, Vado Ligure, Taggia and
Carloforte lij, Milan lmo, the other places of Piedmont pms; the Walser versions (Issime, Gressoney, Alagna,
Formazza) are left out. The versions are cut into sentences with a splitter that also opens a sentence at a
capital after a quote mark ("’L su alura"), and aligned with each of the three Italian texts; the one sharing most
consonant skeletons is kept, and versions with a mean cost per bead above 3 (Roccaforte Ligure, Briga Alta,
Bagnolo, Exilles: speakers who leave out or add sentences) are left out. A bead is kept when its cost is at most 2,
or at most 6 if it shares a quarter of its skeletons with the Italian; the beads after the sentence that the speaker
of Capanne di Marcarolo adds were read as shifted and are dropped. Four versions that the table lacks (Chieri,
Genova, Varazze, Pomaretto) are taken from the records of the Atlas sonore des langues de France et d'Italie of
LISN (atlas.lisn.upsaclay.fr/AtlasI.json, CC BY-NC-SA 4.0), which the same team built from these recordings;
Varazze and Pomaretto fail the cost check, and Chieri and Genova keep their first two beads. All
the pairs were read by eye. --download fetches the page of the table and the atlas records into raw/. clean=0,
group = place (division).
Licence: "Creative Commons NC", for research and cultural use, with the source named.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
import lfsag_tramontana as L

D = L.DATA / "comuni" / "lfsag-tramontana-nw"
L.RAW = D / "raw" / "ita.html.gz"
PLACE = {"Bellino (CN)": "oci_alp", "Prali (TO)": "oci_alp", "Exilles (TO)": "oci_alp",
         "Cogne (AO)": "frp", "Introd (AO)": "frp", "Valpelline (AO)": "frp",
         "Capanne di Marcarolo di Bosio (AL)": "lij", "Roccaforte Ligure (AL)": "lij", "Briga Alta (CN)": "lij",
         "Vado Ligure (SV)": "lij", "Taggia (IM)": "lij", "Carloforte (CA)": "lij", "Milano": "lmo",
         "Frassinetto (TO)": "pms", "Pamparato (CN)": "pms", "Bagnolo Piemonte (CN)": "pms",
         "Campertogno (VC)": "pms", "Corio (TO)": "pms", "Torino": "pms"}


# the speaker of Capanne di Marcarolo adds a sentence that none of the Italian texts has ("A-a fin u vèntu u l'a
# ciantau lì de tià"), and the beads after it are shifted by one: only the first three are kept
KEEP_FIRST = {"Capanne di Marcarolo di Bosio (AL)": 3,
              # the atlas texts of Chieri and Genova leave out the end of the fable: the beads after the second shift
              "Chieri (atlas)": 2, "Genova (atlas)": 2}
# the versions of the Atlas sonore des langues de France et d'Italie (LISN, same team) missing from the table
ATLAS_URL = "https://atlas.lisn.upsaclay.fr/AtlasI.json"
ATLAS_RAW = D / "raw" / "AtlasI.json.gz"
ATLAS = {"Chieri": "pms", "Genova": "lij", "Varazze": "lij", "Pomaretto": "oci_alp"}
SENT = re.compile(r"(?<=[.!?;:»”])\s+(?=[«“\"'‘’(]*[^\W\d_a-zà-ÿ])")


def sentences(par):
    """The sentences of a version: the archive's splitter misses those opening with ’ or ‘ ("’L su alura ...")."""
    return [s.strip() for s in SENT.split(par) if s.strip()]


def body(title, text):
    """The text without the title, unless the title is also the subject of the first sentence ("L'oura é lou
    soulaill se bécachén")."""
    rest = text[len(title):].lstrip() if title and text.startswith(title) else ""
    return L.body(title, text) if rest[:1].isupper() else L.body("", text)


def versions(tab):
    """(lang, place, division, title, text) of the archive's table and of the atlas records it lacks."""
    for div, reg, place, title, text in tab:
        if PLACE.get(place) and text:
            yield PLACE[place], place, div, title, text
    for r in json.loads(gzip.decompress(ATLAS_RAW.read_bytes()))["tabres"]:
        if r.get("name") in ATLAS and r.get("text"):
            yield ATLAS[r["name"]], r["name"] + " (atlas)", r.get("language", ""), "", r["text"]


def rows():
    tab = L.table()
    bases = [sentences(" ".join(b)) for b in L.italian_texts(tab)]
    for lang, place, div, title, text in versions(tab):
        ds = sentences(body(title, text))
        best = None
        for it in bases:
            al = L.gale_church(ds, it)
            cost = sum(c for _, _, c in al) / len(al)
            cog = sum(L.cognates(" ".join(a), " ".join(b)) for a, b, _ in al if a and b) / len(al)
            if best is None or cog > best[0]:
                best = (cog, cost, al)
        if best[1] > 3.0:
            continue          # the version does not follow any of the three Italian texts sentence by sentence
        for a, b, cost in best[2][:KEEP_FIRST.get(place)]:
            d, i = " ".join(a), " ".join(b)
            if a and b and (cost <= 2.0 or cost <= 6.0 and L.cognates(d, i) >= 0.25):
                yield lang, d, "it", i, "", 0, f"{place} ({div})" if div else place


if __name__ == "__main__":
    if "--download" in sys.argv:
        L.RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(L.URL, headers=L.UA)
        L.RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
        time.sleep(1)
        req = urllib.request.Request(ATLAS_URL, headers=L.UA)
        ATLAS_RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
    print(write(D, rows()))
