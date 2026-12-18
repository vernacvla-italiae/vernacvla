"""Phrases of the dictionary of Francesco Petroselli, Vocabolario del dialetto di Blera (Blera, Comune di Blera and
Pro Loco, 2010; Vocabolario dialettale della Tuscia viterbese 2), from the open-access PDF in GUPEA (University of
Gothenburg).

    python fetch/petroselli_blera.py [<data>] [--download]

The entries are written as in the Viterbo dictionary of the same author, and are read by fetch/petroselli_viterbese.py
(see there): the examples of use in italics with the Italian the author gives after them in roman type ("ha
mmésso l zórcio m bócca a la gatta, ha commesso un errore madornale"), and the headwords with their first Italian
sense of 1 to 3 words. clean=0; group = headword. --download fetches the PDF (8 MB) and keeps only the text of the
dictionary pages (34-901) with its bold and italic marks, as given by pdftohtml -xml -i (poppler), gzipped in raw/.
"""
import gzip, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from petroselli_viterbese import UA, pairs

URL = "https://gupea.ub.gu.se/bitstream/2077/24944/1/gupea_2077_24944_1.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "petroselli-blera"
RAW = D / "raw" / "vocabolario.xml.gz"

if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            pdf = pathlib.Path(tmp) / "p.pdf"
            pdf.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read())
            xml = subprocess.run(["pdftohtml", "-xml", "-i", "-f", "34", "-l", "901", "-stdout", str(pdf)],
                                 capture_output=True, check=True).stdout
        RAW.write_bytes(gzip.compress(xml))
    xml = gzip.decompress(RAW.read_bytes()).decode("utf-8")
    write(D, (("cit", d, "it", it, "", 0, h) for d, it, h, _ in pairs(xml, 21, 23)))
