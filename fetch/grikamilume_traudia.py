"""Griko songs and poems of the section "Traùdia" of grikamilume.com (Francesco Penza, 2002, no
longer online), from the copies of the Wayback Machine: folk songs (love songs, stornelli,
lullabies, religious songs, laments) and poems of V. D. Palumbo, Giuseppe and Giannino Aprile,
Franco Corlianò, Cesare De Santis, the Lefons brothers and Domenicano Tondi, each printed in a
two-column table with its Italian translation.

    python fetch/grikamilume_traudia.py <data> [--download]

A table row holds the Griko text and its Italian; lines are paired one to one when both cells have
as many lines and no line is much longer than its partner, else stanza by stanza (whole stanzas, lines joined by " / ") when both have as many stanzas; other rows (titles, notes on the authors) are left out.
The few songs in the Romance dialect of the Salento (the "Strina", the lament collected at Lecce)
are told apart by their function words and get sal. --download fetches the pages (one request every
4.5 s) into raw/ (gzipped); it skips pages already there.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # page: Wayback timestamp
    "Agapi": "20030228110946", "Voci": "20030125002849", "corliano": "20030120163352",
    "desantis": "20030122154900", "giannino": "20030306164508", "gioiosi": "20030125003037",
    "giuseppe": "20030306164122", "lefons": "20030306162045", "ninnenanne": "20030421140343",
    "palumbo": "20030122160321", "religiosi": "20030126121723", "tondi": "20030122161439",
}
D = data_dir() / "griko" / "grikamilume-traudia"
WORD = re.compile(r"[^\W\d_]+", re.U)
GRK = set("ce na to ti en pu me sto sti ston evò esù ise ene ta tus ka ìsela ìsele"
          " jatì panta poddhì emena esena ole olo apò ìrte".split())
ROM = set("lu la li ca nu cu de ci che lle stu sta comu quannu tutti mia cchiù sciati".split())


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for p, ts in PAGES.items():
        out = D / "raw" / f"{p}.htm.gz"
        if out.exists():
            continue
        url = f"https://web.archive.org/web/{ts}id_/http://www.grikamilume.com:80/trauddia/{p}.htm"
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
        out.write_bytes(gzip.compress(data))
        time.sleep(4.5)


def cell(c):
    """Stanzas (lists of lines) of a table cell."""
    c = re.sub(r"(?i)<br\s*/?>", "\n", c)
    c = re.sub(r"(?i)</p>", "\n\n", c)
    c = html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").replace("\x92", "'")
    stanzas, cur = [], []
    for l in c.split("\n"):
        l = " ".join(l.split())
        if l:
            cur.append(l)
        elif cur:
            stanzas.append(cur)
            cur = []
    if cur:
        stanzas.append(cur)
    return stanzas


def lang(lines, default="grk"):
    ws = [w.lower() for l in lines for w in WORD.findall(l)]
    g, r = sum(w in GRK for w in ws), sum(w in ROM for w in ws)
    return "sal" if r > 2 * g and r >= 2 else "grk" if g > 2 * r and g >= 2 else default


def even(us):
    """No unit much longer on one side: a shift by one line shows up as a short line facing a long one."""
    return all(0.4 <= len(x) / len(y) <= 2.5 for x, y in us)


def units(a, b):
    la, lb = [l for s in a for l in s], [l for s in b for l in s]
    if len(la) == len(lb) and len(la) > 2 and even(zip(la, lb)):
        return list(zip(la, lb))
    if len(a) == len(b) and len(a) > 1:
        us = [(" / ".join(sa), " / ".join(sb)) for sa, sb in zip(a, b)]
        if even(us):
            return us
    return []


def rows():
    for p in PAGES:
        t = gzip.decompress((D / "raw" / f"{p}.htm.gz").read_bytes()).decode("latin-1")
        t = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
        for row in re.findall(r"(?is)<tr\b.*?</tr>", t):
            tds = re.findall(r"(?is)<td\b.*?</td>", row)
            if len(tds) != 2:
                continue
            a, b = cell(tds[0]), cell(tds[1])
            us = units(a, b)
            if not us:
                continue
            code = lang([x for x, _ in us])
            for x, y in us:
                c = lang([x], code)                # the Strina mixes Griko and Romance stanzas
                if x.lower() == y.lower():          # refrains such as "to to to" left untranslated
                    continue
                yield c, x, "it", y, "", 0, p


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
