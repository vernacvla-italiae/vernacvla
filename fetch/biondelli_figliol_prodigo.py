"""Parable of the Prodigal Son (Luke 15:11-32) in Gallo-Italic dialects, from B. Biondelli, Saggio sui dialetti
gallo-italici (1853) and A. Rusconi, I parlari del Novarese e della Lomellina (1878), transcribed on wikisource.org
(public domain, transcription CC BY-SA), aligned by verse with the Diodati 1885 and the KJV (ebible.org, public domain).
Run with --download first."""
import re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from trabalza_noci import align as sim_align

INDEX = "La parobola del Figliol Prodigo LMO"
VPL = ("ita1885", "eng-kjv")
# page number: code; left out: 22 (place not identified), 34 and 50 (Valsesia, Piedmontese or Lombard),
# 46 (only verses 11-13 of many villages), 58 (Walser German of Rimella)
EML = (2, 3, 4, 7, 8, 9, 10, 13, 14, 16, 17)
PMS = (11, 15, 19, 20, 21, 23, 25, 28, 31, 33)
LMO = (1, 5, 6, 12, 24, 26, 27, 29, 30, 32, 35, 36, 37, 38) + tuple(range(39, 58))
LANG = {**{n: "eml" for n in EML}, **{n: "pms" for n in PMS}, **{n: "lmo" for n in LMO}, 18: "lij"}
for n in (46, 50):
    LANG.pop(n, None)


def get(url, tries=5):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": "vernacvla/0.1 (https://github.com/vernacvla-italiae; research corpus)"})
    try:
        return urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        if e.code != 429 or not tries:
            raise
        time.sleep(30)
        return get(url, tries - 1)


def raw_page(title):
    return get("https://wikisource.org/w/index.php?" + urllib.parse.urlencode(dict(action="raw", title=title)))


def download(raw):
    (raw / "wiki").mkdir(parents=True, exist_ok=True)
    (raw / "index.wiki").write_bytes(raw_page(INDEX))
    for n in sorted(LANG):
        fn = raw / "wiki" / f"{n:02d}.wiki"
        if not fn.exists():
            fn.write_bytes(raw_page(f"{INDEX}/{n}"))
    for v in VPL:
        if not (raw / f"{v}_vpl.zip").exists():
            (raw / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))


def luke15(raw, v):
    out = {}
    for line in zipfile.ZipFile(raw / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"LUK 15:(\d+) (.*)", line)
        if m and int(m[1]) >= 11:
            out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]),
                                    m[2].replace("[", "").replace("]", ""))
    return out


def sections(fn, title):
    """(name, verse lines) of each version on a page: a page holds one version or several under ==== headings;
    a verse is a line ending in <br>, with the wiki markup removed."""
    out = [[title, []]]
    for l in open(fn, encoding="utf-8").read().split("\n"):
        h = re.match(r"\s*====\s*(.*?)\s*====", l)
        if h:
            out.append([h[1], []])
        elif re.search(r"(?i)<br\s*/?>\s*$", l):
            l = re.sub(r"(?i)<br\s*/?>|'{2,}|\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", l).strip()
            if sum(c.isalpha() for c in l) >= 3:
                out[-1][1].append(l)
    clean = lambda x: re.sub(r"\s*\(.*?\)|\[\[|\]\]", "", re.sub(r"^Dial[eèé]c?t+\s+(de\s+|da\s+)?", "", x))
    return [(clean(name), vs) for name, vs in out if vs]


def align(vs, it):
    """[(dialect line, verse)]: 22 lines go one per verse; otherwise (a verse left out, merged or split) the cognate-
    weighted alignment of trabalza_noci, keeping only the one-to-one links whose neighbours are one-to-one too."""
    ref = [it[k] for k in range(11, 33)]
    if len(vs) == 22:
        return list(zip(vs, range(11, 33)))
    beads, v = [], 11
    for a, b in sim_align(vs, ref):
        beads.append((a, v if len(a) == len(b) == 1 else None))
        v += len(b)
    return [(a[0], k) for i, (a, k) in enumerate(beads)
            if k and all(beads[j][1] for j in (i - 1, i + 1) if 0 <= j < len(beads))]


def main():
    raw = data_dir() / "comuni/biondelli-figliol-prodigo/raw"
    if "--download" in sys.argv:
        download(raw)
        return
    names = dict((int(n), t.strip()) for n, t in re.findall(r"\[\[" + re.escape(INDEX) + r"/(\d+)\|\d+-?\s*([^\]]+)\]\]",
                                                            open(raw / "index.wiki", encoding="utf-8").read()))
    it, en = luke15(raw, "ita1885"), luke15(raw, "eng-kjv")
    rows, n_ver = [], 0
    for n, lang in sorted(LANG.items()):
        for g, vs in sections(raw / "wiki" / f"{n:02d}.wiki", names[n]):
            g = f"{n}-{g}"
            if not 20 <= len(vs) <= 24:
                print(n, g, len(vs), "lines: skipped", file=sys.stderr)
                continue
            n_ver += 1
            for t, k in align(vs, it):
                rows += [(lang, t, "it", it[k], "", 1, g), (lang, t, "en", en[k], "", 1, g)]
    print(n_ver, "versions", file=sys.stderr)
    write(raw.parent, rows)


main()
