"""Translation exercises of the "Gramàtica piemontèisa" on pms.wikisource: each exercise gives Italian sentences (or
words) separated by " - " and the page of solutions gives their Piedmontese in the same order; CC BY-SA 4.0.

    python fetch/gramatica_esercissi.py <data> [--download]

An exercise is aligned item by item only when both sides have the same number of items; alternatives in parentheses
("mangg-rai (mangërai)") are dropped. All pairs are clean=0 (training only); group = exercise number.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "piemontese" / "gramatica-esercissi"
RAW = OUT / "raw" / "pages.json.gz"
BASE = "Lenga piemontèisa/Gramàtica piemontèisa/Esercissi"
PAGES = {"it": BASE, "pms": BASE + "/Solussion dj'esercissi"}

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    got = {}
    for k, title in PAGES.items():
        url = "https://pms.wikisource.org/w/index.php?" + urllib.parse.urlencode({"title": title, "action": "raw"})
        got[k] = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")
        time.sleep(1)
    RAW.write_bytes(gzip.compress(json.dumps(got, ensure_ascii=False).encode("utf-8")))

pages = json.loads(gzip.decompress(RAW.read_bytes()))


def exercises(text):
    out = {}
    for m in re.finditer(r"===\s*Esercissi n\.\s*(\d+)\s*===(.*?)(?====|\Z)", text, re.S):
        body = [l for l in m[2].splitlines() if l.strip() and not re.match(r"\s*(?:''|\(?\[\[)", l)]
        body = re.sub(r"\s*\([^)]*\)", "", " ".join(body))
        out[int(m[1])] = [x.strip(" .'") for x in re.split(r"\s+-\s+", body) if x.strip(" .")]
    return out


# typos of the Italian page, checked against the Piedmontese of the solutions
TYPOS = {"La zuppa cuore al": "La zuppa cuoce al", "codfa": "coda", "Ha ricevuto un mazzo": "Ho ricevuto un mazzo",
         "gli tocca-": "gli tocca"}

it, pms = exercises(pages["it"]), exercises(pages["pms"])
rows = []
for n in sorted(it):
    a, b = it[n], pms.get(n, [])
    if len(a) != len(b):
        print(f"exercise {n}: {len(a)} it, {len(b)} pms, skipped", file=sys.stderr)
        continue
    for x, y in zip(a, b):
        for bad, good in TYPOS.items():
            x = x.replace(bad, good)
        rows.append(("pms", y, "it", x, "", 0, f"es{n}"))  # training only: clean pairs would change the test sets
write(OUT, rows)
