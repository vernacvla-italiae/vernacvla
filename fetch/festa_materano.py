"""F. P. Festa, Saggio di traduzioni e poesie originali popolari in dialetto materano (Matera, Conti, 1872): the
three translations of the book, each printed after its Italian text ("Testo", "Traduzione"): G. Giusti, Il
creatore e il suo mondo (26 stanzas) and La ghigliottina a vapore (6 stanzas), and P. Manara's sonnet Alla
campana dei morti, paired stanza by stanza (quatrains and tercets for the sonnet); and the sonnet Due bambini
in una culla (Rivista Illustrata, Milano 1878) with Festa's translation, from his Nuove poesie e prosa in dialetto
materano (Commons, File:Nuove poesie e prosa in dialetto materano - Francesco Festa.djvu, pp. 26-27). Public
domain.

    python fetch/festa_materano.py [<data>]

The scan is on Wikimedia Commons (File:Saggio di traduzioni e poesie in dialetto Materano - Francesco
Festa.djvu); nap.wikisource has only 4 of its 38 pages, as raw OCR, so the 14 pages of the translations were
transcribed from the page images into raw/transcription.tsv (poem, stanza, italian, materano; verse lines
joined by " / "). The translations are free in places (the last stanza of La ghigliottina names Napoleon III
instead of the Duke of Modena), so clean=0; group = poem.
"""
import csv, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

D = data_dir() / "lucano" / "festa-materano"
with open(D / "raw" / "transcription.tsv", encoding="utf-8") as f:
    write(D, [("luc", r["materano"], "it", r["italian"], "", 0, r["poem"])
              for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)])
