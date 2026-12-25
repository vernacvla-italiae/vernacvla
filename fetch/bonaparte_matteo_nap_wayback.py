"""Gospel of Matthew in Neapolitan, "Lo Santo Vangelio de Nuosto Signore Giesu Cristo seconno Matteo" (London,
1861, one of the dialect versions printed for L.-L. Bonaparte, "da un letterato della citta di Napoli"), as
transcribed by scrutatio.it under /bibbia/vangelo/sanmatteonapoletano/<chapter>; the site removed its dialect
Gospels in 2026 and the Wayback Machine keeps only chapters 1 and 20. Each verse is paired with the Italian
Diodati 1885 and the English KJV (ebible.org, public domain), read from the copies already in
data/comuni/bonaparte-matteo/raw. Public domain text (1861).

    python fetch/bonaparte_matteo_nap_wayback.py [<data>] --download   # the 2 captures, one every 4.5 s
    python fetch/bonaparte_matteo_nap_wayback.py [<data>]

clean=0; group = "napoletano-MAT-<chapter>".
"""
import gzip, html, re, sys, time, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
CAPTURES = {1: "20260515080450", 20: "20260617230646"}
URL = "https://web.archive.org/web/{ts}id_/https://www.scrutatio.it/bibbia/vangelo/sanmatteonapoletano/{c}"
WAIT = 4.5


def get(url):
    time.sleep(WAIT)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()


def verses(page):
    """{verse: text}: the page lists the 28 chapter links twice, then verse number and verse text on
    alternate lines; the verses are the pairs (n, text) after the last run of chapter numbers."""
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    lines = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", s)).split("\n") if l.strip()]
    end = next(i for i, l in enumerate(lines) if l.startswith("www.scrutatio.it"))
    out, i = {}, end - 1
    while i > 0 and not lines[i].isdigit() and lines[i - 1].isdigit():  # walk back over (n, text) pairs
        n = int(lines[i - 1])
        if out and n != min(out) - 1:
            break
        out[n] = lines[i]
        i -= 2
    return out


def bible(raw, v):
    out = {}
    for line in zipfile.ZipFile(raw / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            t = m[3].replace("[", "").replace("]", "").strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})",
                                               lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def recase(s):
    """The first word of chapter 1 is in capitals in the print ("LIBERO de la razza")."""
    return re.sub(r"^[A-Z]{2,}\b", lambda m: m[0].capitalize(), s)


def main():
    download = "--download" in sys.argv
    sys.argv = [a for a in sys.argv if a != "--download"]
    d = data_dir()
    out = d / "napoletano" / "bonaparte-matteo-wayback"
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    if download:
        for c, ts in CAPTURES.items():
            fn = raw / f"MAT{c:02d}.html.gz"
            if not fn.exists():
                fn.write_bytes(gzip.compress(get(URL.format(ts=ts, c=c))))
        return
    ref = d / "comuni" / "bonaparte-matteo" / "raw"
    it, en = bible(ref, "ita1885"), bible(ref, "eng-kjv")
    rows = []
    for c in CAPTURES:
        vs = verses(gzip.decompress((raw / f"MAT{c:02d}.html.gz").read_bytes()).decode("utf-8", "replace"))
        print("chapter", c, len(vs), "verses", file=sys.stderr)
        for v, t in sorted(vs.items()):
            t = recase(re.sub(r"\s+", " ", t))
            for pivot, b in (("it", it), ("en", en)):
                if (c, v) in b and 0.5 <= len(t) / len(b[c, v]) <= 2:
                    rows.append(("nap", t, pivot, b[c, v], "", 0, f"napoletano-MAT-{c}"))
    write(out, rows)


main()
