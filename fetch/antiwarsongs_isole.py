"""Songs in Sicilian and Sardinian of Canzoni contro la guerra / Antiwar Songs (antiwarsongs.org), each with
the Italian and English translations that the site prints under it, aligned by stanza and by line.

    python fetch/antiwarsongs_isole.py <data> [--download]

--download reads the site's lists of the songs whose language is Siciliano (langcode scn) and Sardo
(langcode srd) and fetches every song page (one request a second) into raw/pages/<id>.html.gz; pages
already there are not fetched again, so an interrupted download can be resumed.

A song page has a box for each version, headed "Lingua: ..." and followed by the lyrics in a <div
class="... song-lyrics">. The first box is the original: songs whose first box is not Siciliano or Sardo
(Sicilian or Sardinian translations of songs in other languages) are left out. Each Italian or English
version is paired with the closest Sicilian or Sardinian version above it (a page can give other variants
of the song, each followed by its translation); versions in other languages are ignored, also when the
header says Italiano or Inglese but the lyrics have letters of other languages (ą, ł, ñ, ç, ...). The lyrics are
cut into stanzas at blank lines, stanza numbers ("1.", "2 ") and lines in capitals only (titles) are
dropped, and a translation is aligned with the original when both have the same number of stanzas (also
after dropping a first stanza of one line on either side): a stanza gives line pairs when both sides have
the same number of lines, the whole stanza otherwise; when the stanzas differ but the lines are as many
on both sides, line pairs. Translations that do not align are left out. Songs whose language is given
with a variety of another area (Siciliano "(Calabrese ...)", "(Pugliese salentino)", Sardo "(Gallurese)",
"(Sassarese)") or whose introduction mentions Calabria, Salento, Apulia, Naples, Gallura or Sassari are
left out, since the site files some Calabrian, Salentine, Gallurese and Sassarese songs under Siciliano
and Sardo; moreover a Sardo song is dropped when its articles and prepositions of the north (lu, li, la,
lo, di) are at least as many as those of Logudorese and Campidanese (su, sa, sos, sas, is, de). The texts
are songs of the 18th to 21st century, many of them protected, and the translations are by the site's
contributors: clean=0, group = song id.
"""
import gzip, html, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.antiwarsongs.org/"
LANGS = {"scn": "Siciliano", "srd": "Sardo"}
PIVOTS = {"Italiano": "it", "Inglese": "en"}
OK_SUB = set("catanese palermitano ennese messinese agrigentino trapanese siracusano ragusano nisseno "
             "logudorese nuorese campidanese cagliaritano".split())
ELSEWHERE = re.compile(r"(?i)calabr|salent|lecce|pugli|reggin|napolet|gallur|sassar|portotorr")
NORTH = set("lu li la lo di".split())     # articles and prepositions of Sassarese and Gallurese
SOUTH = set("su sa sos sas is de".split())  # of Logudorese and Campidanese


FOREIGN = set("ąęłśżźćńőűřšžčěůñçãõßøåœ")  # letters of neither Italian nor English


def foreign(st):
    """A version in another language under a wrong "Lingua:" header (song 49338 files a Polish one as Italiano)."""
    letters = [c for c in " ".join(sum(st, [])).lower() if c.isalpha()]
    return sum(c in FOREIGN for c in letters) > 0.005 * len(letters)


def get(url):
    for attempt in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception:
            time.sleep(30 * (attempt + 1))
    sys.exit(f"{url}: too many errors, run again later")


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    for code in LANGS:
        lst = get(f"{SITE}do_search.php?lang=it&langcode={code}&stessaling=1")
        (raw / f"list-{code}.html.gz").write_bytes(gzip.compress(lst))
        time.sleep(1)
        for i in sorted(set(re.findall(rb'canzone\.php\?id=(\d+)', lst)), key=int):
            f = pages / f"{i.decode()}.html.gz"
            if f.exists():
                continue
            f.write_bytes(gzip.compress(get(f"{SITE}canzone.php?id={i.decode()}&lang=it")))
            time.sleep(1)


def stanzas(div):
    s = re.sub(r"(?i)<br\s*/?>", "\n", re.sub(r"\s*\n\s*", " ", div))
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\r", "").replace("\xa0", " ")
    out = []
    for block in re.split(r"\n\s*\n", s):
        lines = []
        for ln in block.split("\n"):
            ln = re.sub(r"^\s*\d+\s*[.)]?\s+", "", ln.replace("\u200e", ""))
            ln = re.sub(r"\s*(?:\[\d+\]|\(\d+\))", "", ln)               # footnote marks
            ln = " ".join(ln.split())
            if not ln or (ln.upper() == ln and re.search(r"[A-Z]{3}", ln)):
                continue
            lines.append(ln)
        if lines:
            out.append(lines)
    return out


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def versions(page):
    """[(language, variety in brackets, comment, stanzas)] in the order of the page."""
    out = []
    marks = [m for m in re.finditer(r'class="boxlingua">Lingua:\s*(.*?)</div>', page, re.S)]
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(page)
        seg = page[m.end():end]
        d = re.search(r'<div class="testo article-content song-lyrics">(.*?)</div>', seg, re.S)
        if d:
            label = plain(m.group(1))
            sub = re.search(r"\((.*)\)", label)
            comment = " ".join(re.findall(r'<div class="commento article-content">(.*?)</div>', seg[:d.start()], re.S))
            out.append((label.split("(")[0].strip(), sub.group(1).strip().lower() if sub else "", plain(comment),
                        stanzas(d.group(1))))
    return out


def align(a, b):
    """Stanza lists of the original and of a translation -> [(text, ref)], or [] if they do not align."""
    for x, y in ((a, b), (a[1:], b) if len(a[0]) == 1 else (None, None), (a, b[1:]) if len(b[0]) == 1 else (None, None)):
        if x is None or len(x) != len(y) or not x:
            continue
        pairs = []
        for s, t in zip(x, y):
            if len(s) == len(t):
                pairs += list(zip(s, t))
            else:
                pairs.append((" ".join(s), " ".join(t)))
        return pairs
    x, y = sum(a, []), sum(b, [])
    return list(zip(x, y)) if len(x) == len(y) else []


def rows(raw):
    for code, name in LANGS.items():
        ids = re.findall(r'canzone\.php\?id=(\d+)', gzip.open(raw / f"list-{code}.html.gz", "rt", encoding="utf-8").read())
        for i in sorted(set(ids), key=int):
            f = raw / "pages" / f"{i}.html.gz"
            if not f.exists():
                continue
            page = gzip.open(f, "rt", encoding="utf-8", errors="replace").read()
            vs = versions(page)
            if not vs or vs[0][0] != name or vs[0][1] not in OK_SUB | {""} or ELSEWHERE.search(vs[0][2]) or not vs[0][3]:
                continue
            text = " ".join(sum(vs[0][3], [])).lower()
            if code == "scn" and len(re.findall(r"[cg]hj", text)) > 2:     # Calabrian spelling
                continue
            if code == "srd":
                words = re.findall(r"\w+", " ".join(sum(vs[0][3], [])).lower())
                if sum(w in NORTH for w in words) >= sum(w in SOUTH for w in words):
                    continue
            orig = vs[0][3]
            for lang, sub, _, st in vs[1:]:
                if lang == name:
                    orig = st if sub in OK_SUB | {""} else []
                elif lang in PIVOTS and orig and st and not foreign(st):
                    for text, ref in align(orig, st):
                        yield code, text, PIVOTS[lang], ref, "", 0, f"aws-{i}"


def main():
    d = data_dir() / "comuni/antiwarsongs-isole"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()
