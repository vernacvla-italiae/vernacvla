"""Valdôtain songs with their Italian translation from Tapazovaldoten (tapazovaldoten.altervista.org), the site of
André Navillod on the traditional music of the Aosta Valley: songs of the abbé Cerlogne (La pastorala, the patois
imitation of the Marseillaise, Le vëpre de Cogne), popular songs (La clicca dzeusta, La fenna consolaye, Dansa pa
dessu lo fen, Pome de bon, Dussu la paie, ...) and the site's own patois renderings of old Savoyard noëls (Bellaz,
Ma mare, Au de lota, Iacottin gringotin, Nouvelles nouvelles, Robin robin) and of Sumer is icumen in, each printed
line by line in a table with the Italian beside it.

    python fetch/tapazovaldoten.py <data> [--download]

--download fetches the song pages linked from the page of traditional music, one a second, into raw/ (gzipped).
The songs in French are left out; for each song page the columns holding patois and Italian are listed in SONGS
below. A pair is one line of a stanza (headers, stanza numbers, "Air:" lines and lines with an empty side are
skipped, and so are credits and lines cut short with "etc."). lang frp, clean=0, group = song page and table.
"""
import gzip, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "http://tapazovaldoten.altervista.org/"
OUT = data_dir() / "francoprovenzale" / "tapazovaldoten"
RAW = OUT / "raw"
# page: [(table index, patois column, Italian column), ...]
SONGS = {
    "la_pastorala_cerlogne": [(0, 0, 2), (1, 0, 1), (2, 0, 1)],
    "la_marseillaise_cerlogne": [(0, 0, 1)],
    "le_vepre_de_cogne": [(0, 0, 1)],
    "la_clicca_dzeusta": [(0, 0, 1)],
    "la_fenna_consolaye": [(0, 0, 1)],
    "pome_de_bon": [(0, 0, 1)],
    "di_mamma_di_me_ve": [(0, 0, 1)],
    "la_jambe_me_fait_mal": [(1, 0, 1)],
    "dansa_pa": [(0, 0, 1), (1, 0, 1), (2, 0, 1), (2, 2, 3)],
    "dussu_la_paie": [(0, 0, 1)],
    "bellaz": [(0, 2, 3)],
    "ma_mare": [(0, 2, 3)],
    "au_de_lota": [(0, 2, 3)],
    "iacottin_gringotin": [(0, 2, 3)],
    "nouvelles_nouvelles": [(0, 2, 3)],
    "robin_robin": [(0, 2, 3)],
    "sumer_is_icumen_in": [(0, 3, 4)],
}
SKIP = re.compile(r"(?i)^(?:air|paroles|parole|melodia|versione|testo|traduzione|on conten|refren|refrain)\b|^[\d\s()]*$|^\(.*\)$"
                  r"|\b(?:etc|ecc)\.")


def cell(c):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split())


def rows():
    for page, specs in SONGS.items():
        s = gzip.open(RAW / f"{page}.html.gz").read().decode("latin-1")
        tables = re.findall(r"<table.*?</table>", s, re.S)
        for k, a, b in specs:
            trs = re.findall(r"<tr.*?</tr>", tables[k], re.S)
            body = tables[k].split("<tbody>", 1)[1] if "<tbody>" in tables[k] else None
            if body is not None:
                trs = re.findall(r"<tr.*?</tr>", body, re.S)
            for tr in trs:
                cells = [cell(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if len(cells) <= max(a, b):
                    continue
                frp, it = cells[a], cells[b]
                if not frp or not it or SKIP.search(frp) or SKIP.search(it) or frp.isupper():
                    continue
                frp = re.sub(r"\s*\(\d\)|^\(refr\.\)\s*", "", frp)
                it = re.sub(r"\s*\(\d\)", "", it)
                yield "frp", frp, "it", it, "", 0, f"{page}:{k}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.mkdir(parents=True, exist_ok=True)
        for page in SONGS:
            time.sleep(1)
            req = urllib.request.Request(f"{SITE}canzoni/{page}.html", headers=UA)
            (RAW / f"{page}.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=60).read()))
    write(OUT, rows())
