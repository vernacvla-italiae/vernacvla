"""G. Finamore, Documenti dialettali (Teramo, Rivista Abruzzese, 1903): dialect poems and songs from thirteen
Abruzzese towns (Casoli, Tocco Casauria, Vasto, Palena, Colledimacine, Scanno, Colledara, Civitella Casanova,
Teramo, Atri, Francavilla al Mare, Chieti), each printed with Finamore's line-by-line Italian translation in the
facing column, plus the word list of the Vasto pronunciation note. Public domain.

    python fetch/finamore_documenti.py [<data>]

The scan is on Wikimedia Commons (File:Documenti dialettali - Finamore.djvu, 56 pages); nap.wikisource has no
transcribed page and the OCR of the photographed pages is poor, so the parallel pages were transcribed from the
page images into raw/transcription.tsv (piece, stanza, abruzzese, italian; one verse line per row). Lines are
joined by " / " into one pair per stanza, so that a translation that shifts a word across lines stays paired;
title rows and the Vasto word list give one pair per row. Finamore's glosses in round brackets are dropped from
the Italian ("non ha avvento (posa)" -> "non ha avvento") and his square-bracketed supplements kept
("a [la] casa" -> "a la casa"). clean=0; group = town and piece.
"""
import csv, re, sys, pathlib
from itertools import groupby
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

D = data_dir() / "abruzzese" / "finamore-documenti-dialettali"


def italian(s):
    s = re.sub(r"\s*\([^()]*\)", "", s)
    s = re.sub(r"\[([^\[\]]*)\]", r"\1", s)
    return re.sub(r"\s+", " ", s.replace("«", "").replace("»", "")).strip()


def dialect(s):
    return re.sub(r"\s+", " ", s.replace("«", "").replace("»", "")).strip()


with open(D / "raw" / "transcription.tsv", encoding="utf-8") as f:
    lines = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))

rows = []
for (piece, stanza), grp in groupby(lines, key=lambda r: (r["piece"], r["stanza"])):
    grp = list(grp)
    if stanza in ("title", "words"):
        for r in grp:
            rows.append(("abr", dialect(r["abruzzese"]), "it", italian(r["italian"]), "", 0, piece))
    else:
        rows.append(("abr", " / ".join(dialect(r["abruzzese"]) for r in grp), "it",
                     " / ".join(italian(r["italian"]) for r in grp), "", 0, piece))
write(D, rows)
