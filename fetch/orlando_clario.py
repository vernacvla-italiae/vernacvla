"""Il primo canto de Orlando furioso in lingua venetiana of Benedetto Clario (Venezia, Bindoni, 1554),
from the transcription on vec.wikisource, aligned octave by octave with Ariosto's canto I on
it.wikisource ("Orlando furioso (1928)/Canto 1").

    python fetch/orlando_clario.py <data> [--download]

Clario renders the first 59 octaves of the canto one by one in a burlesque Venetian (the last one
is Ariosto's 59, "Cosí dice egli; e mentre s'apparecchia", "Cusi ello dise e cosi apparichieva"),
so the n-th octave of the Venetian is paired with the n-th of Ariosto. The rendering is free and
sometimes changes the sense (the dedication to Ippolito d'Este becomes a joke on Apollo), so no
pair is clean; group is the octave number. --download fetches the two pages as rendered HTML
through the MediaWiki API (two requests) and keeps their text in raw/.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "orlando-clario"
PAGES = {"clario": ("vec", "Il primo canto de Orlando furioso in lingua venetiana"),
         "ariosto": ("it", "Orlando furioso (1928)/Canto 1")}

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for name, (wiki, title) in PAGES.items():
        q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json",
                                    "formatversion": 2})
        r = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?{q}", headers=UA)
        t = json.loads(urllib.request.urlopen(r, timeout=60).read())["parse"]["text"]
        t = re.sub(r"<br\s*/?>|</p>|</div>", "\n", t)
        t = html.unescape(re.sub(r"<[^>]+>", "", t))
        (D / "raw" / f"{name}.txt.gz").write_bytes(gzip.compress(t.encode("utf-8")))
        time.sleep(1)

read = lambda name: gzip.decompress((D / "raw" / f"{name}.txt.gz").read_bytes()).decode("utf-8")
PAGE = re.compile(r"^\[p\.")

# Clario: the verse from the first line to "IL FINE.", 8 lines an octave.
t = read("clario")
t = t[t.index("Le Fie, l’Amor"):t.index("IL FINE.")]
lines = [s.strip() for s in t.split("\n") if s.strip() and not PAGE.match(s.strip())]
assert len(lines) % 8 == 0, len(lines)
ven = [lines[i:i + 8] for i in range(0, len(lines), 8)]

# Ariosto: a line holding only the octave number (after the page CSS for the first) opens an octave.
ita, cur = {}, None
for s in (s.strip() for s in read("ariosto").split("\n")):
    m = re.search(r"(?:^|\})(\d+)$", s)
    if m and (s.isdigit() or s.endswith("}" + m.group(1))):
        cur = int(m.group(1))
        ita[cur] = []
    elif cur and s and not PAGE.match(s):
        ita[cur].append(s)
ita = {k: v[-8:] for k, v in ita.items()}            # octave 1 is preceded by the argument of the canto

rows = []
for n, oct_ in enumerate(ven, 1):
    assert len(ita[n]) == 8, n
    rows.append(("vec", " / ".join(oct_), "it", " / ".join(ita[n]), "", 0, f"ottava-{n}"))
write(D, rows)
