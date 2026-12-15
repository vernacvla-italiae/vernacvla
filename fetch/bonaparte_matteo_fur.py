"""Gospel of Matthew in Friulian, "volgarizzato in dialetto friulano dal conte Pietro dal Pozzo" (London, 1860,
printed for L.-L. Bonaparte), from the text layer of the DjVu of the Google scan on Wikimedia Commons (the
it.wikisource transcription has only 3 pages), aligned by verse with the Italian Diodati 1885 and the English KJV
(ebible.org, public domain; read from veneto/bonaparte-matteo/raw, see fetch/bonaparte_matteo.py).

    python fetch/bonaparte_matteo_fur.py <data> [--download]

Verse numbers open a line; a chapter starts at the "CHAP." heading of the next chapter that is not followed by a page
number (the running heads "CHAP. N." and "S. MATIE." are dropped); a first verse whose drop capital the OCR split
off is left out. A verse is kept only when its start and its end are both certain: the next
number is the next verse, or the verse is the last of its chapter in the Diodati. The text follows the Vulgate
(Matthew 17:14 = 17:14-15 of the Diodati and KJV). OCR text: clean=0, group = chapter.
"""
import gzip, json, re, sys, time, zipfile, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

FILE = "File:Pietro dal Pozzo - Il Vangelo di S. Matteo volgarizzato in dialetto friulano.djvu"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
d = data_dir()
D = d / "friulano" / "bonaparte-matteo"
RAW = D / "raw" / "dalpozzo-textlayer.json.gz"
BIB = d / "veneto" / "bonaparte-matteo" / "raw"

if "--download" in sys.argv and not RAW.exists():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    q = urllib.parse.urlencode({"action": "query", "titles": FILE, "prop": "imageinfo", "iiprop": "metadata",
                                "format": "json"})
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers=UA)
    meta = json.loads(urllib.request.urlopen(req, timeout=120).read())
    m = next(iter(meta["query"]["pages"].values()))["imageinfo"][0]["metadata"]
    pages = next(x for x in m if x["name"] == "text")["value"]
    RAW.write_bytes(gzip.compress(json.dumps([p["value"] for p in pages], ensure_ascii=False).encode()))
    time.sleep(1)


def bible(v):
    out = {}
    for line in zipfile.ZipFile(BIB / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            t = m[3].replace("[", "").replace("]", "").strip()
            out[int(m[1]), int(m[2])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def keys(c, v):
    if c != 17 or v < 14:
        return [(c, v)]
    return [(17, 14), (17, 15)] if v == 14 else [(17, v + 1)]


it, en = bible("ita1885"), bible("eng-kjv")
last = {}
for c, v in it:
    last[c] = max(last.get(c, 0), v)
last[17] -= 1

ROMAN = dict(I=1, V=5, X=10, L=50)


def roman(r):
    n = 0
    for x, y in zip(r, r[1:] + " "):
        n += -ROMAN[x] if ROMAN.get(y, 0) > ROMAN[x] else ROMAN[x]
    return n


pages = json.loads(gzip.decompress(RAW.read_bytes()))
lines = [l.strip() for p in pages[10:] for l in p.split("\n") if l.strip()]
segs, c, v, cur, frag = [], 0, 0, None, False
for i, l in enumerate(lines):
    h = re.fullmatch(r"[CÇ]HAP\s*\.?\s*([IVXL]+)\s*\.?", l)
    if h:
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if roman(h[1]) == c + 1 and not re.fullmatch(r"\d+", nxt):    # a heading, not a running head
            if cur:
                cur[3] = cur[1] == last.get(cur[0])
                segs.append(cur)
            c, v, cur = c + 1, 1, [c + 1, 1, [], False]
            frag = re.fullmatch(r"[A-ZÀ-Ý]{1,4}", lines[i - 1]) is not None
        continue
    if re.fullmatch(r"\d{1,3}|S\.\s*MATIE\s*\.?|STRANGEWAYS.*", l):        # page numbers, running heads
        continue
    if re.fullmatch(r"[A-ZÀ-Ý\W]{1,4}", l):           # a piece of a drop capital: the first verse is broken
        frag = True
        continue
    m = re.match(r"(\d{1,2})\s*(\D.*)", l)
    if m and cur and v < int(m[1]) <= v + 3:
        cur[3] = int(m[1]) == v + 1 and not (v == 1 and frag)
        segs.append(cur)
        v = int(m[1])
        cur = [c, v, [m[2]], False]
    elif cur:
        cur[2].append(l)
if cur:
    cur[3] = cur[1] == last.get(cur[0])
    segs.append(cur)

rows, n = [], 0
for c, v, ls, ok in segs:
    if not ok:
        continue
    t = ""
    for l in ls:
        t = t[:-1] + l if t.endswith("-") else (t + " " + l).strip()
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    ks = keys(c, v)
    if not all(k in it for k in ks):
        continue
    ref = " ".join(it[k] for k in ks)
    if not 0.5 <= len(t) / len(ref) <= 2 or re.search(r"\S{18,}", t):   # boundary elsewhere, or spaces lost
        continue
    n += 1
    rows.append(("fur", t, "it", ref, "", 0, f"MAT-{c}"))
    if all(k in en for k in ks):
        rows.append(("fur", t, "en", " ".join(en[k] for k in ks), "", 0, f"MAT-{c}"))
print(n, "verses in", len({r[6] for r in rows}), "chapters", file=sys.stderr)
write(D, rows)
