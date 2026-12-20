"""La tramontana e il sole in the dialects of Campania, Irpinia, the Cilento, Abruzzo and Basilicata, from the speech
archive "Tramontane" of the Laboratorio di Fonetica Sperimentale "Arturo Genre" (LFSAG, University of Turin), each
written version aligned by sentences with the Italian text the speaker translated -> comuni/lfsag-tramontana-nap.

    python fetch/lfsag_tramontana_nap.py [<data>] [--download]

As lfsag_tramontana.py, whose reader and aligner this converter uses with the rows of the regions Campania,
Irpinia and Cilento (nap), Abruzzo (abr) and Lucania (luc); the row of Isernia, filed by the archive with the
division "Molisano", is mol. --download fetches the one page of the table into raw/. clean=0, group = place
(division). Licence: "Creative Commons NC", for research and cultural use, with the source named.
"""
import gzip, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
import lfsag_tramontana as L

D = L.DATA / "comuni" / "lfsag-tramontana-nap"
L.RAW = D / "raw" / "ita.html.gz"
L.REGION = {"Campania": "nap", "Irpinia": "nap", "Cilento": "nap", "Abruzzo": "abr", "Lucania": "luc"}

if __name__ == "__main__":
    if "--download" in sys.argv:
        L.RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(L.URL, headers=L.UA)
        L.RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
        time.sleep(1)
    rows = ((("mol" if "(Molisano)" in r[6] else r[0]),) + tuple(r[1:]) for r in L.rows())
    print(write(D, rows))
