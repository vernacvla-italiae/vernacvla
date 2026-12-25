"""The glossary of Salvatore Di Giacomo, *Poesie* (Napoli, Ricciardi, 1907; 2nd ed.), pages 423-433 of the
book (djvu pages 427-437 of File:Poesie - Salvatore di Giacomo.djvu on Commons): the Neapolitan words and phrases
of the poems with Di Giacomo's Italian rendering. Public domain (Di Giacomo, 1860-1934).

    python fetch/digiacomo_poesie_glossario.py [<data>] --download   # the OCR pages of nap.wikisource, gzipped
    python fetch/digiacomo_poesie_glossario.py [<data>]

nap.wikisource has these pages only as unproofread OCR (level 1, BrolloBot), with errors in both columns
("palieco — tleccadenli" for "palicco — steccadenti"), so the entries were transcribed from the page images
into raw/transcription.tsv (page, neapolitan, italian; one sub-entry per row: "pezza — straccio; mettere na
pezza — rattoppare" gives two rows). Entries that describe instead of translating ("corr. di « bouquet »",
"nel senso di ...", "dim. di ...", "v. ...") and grammatical notes ("pass. defin.: abbelette") are left out;
the Italian keeps Di Giacomo's words, without his parenthesised comments. clean=0; group = djvu page.
"""
import csv, gzip, json, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
INDEX = "Poesie - Salvatore di Giacomo.djvu"
PAGES = range(427, 438)


def download(raw):
    titles = "|".join(f"Paggena:{INDEX}/{p}" for p in PAGES)
    q = dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles=titles, format="json")
    req = urllib.request.Request("https://nap.wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
    time.sleep(1)
    (raw / "ocr_pages.json.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))


def main():
    get = "--download" in sys.argv
    sys.argv = [a for a in sys.argv if a != "--download"]
    out = data_dir() / "napoletano" / "digiacomo-poesie-glossario"
    if get:
        download(out / "raw")
        return
    with open(out / "raw" / "transcription.tsv", encoding="utf-8") as f:
        rows = [("nap", r["neapolitan"], "it", r["italian"], "", 0, f"poesie-p{r['page']}")
                for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)]
    write(out, rows)


main()
