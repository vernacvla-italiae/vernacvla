"""Li fioreti de messê san Francescho, the Genoese version of the Fioretti di San Francesco in the manuscript Marston
56 of the Beinecke Library (1465), as transcribed on lij.wikisource, aligned chapter by chapter with the Tuscan
Fioretti on it.wikisource (each Genoese chapter names its Tuscan chapter). The transcription's editorial marks are
resolved: expanded abbreviations (short italics inside a word) and letters to add in brackets are kept, letters to
expunge (in parentheses), struck words and [sic] are dropped, and the gaps filled from the Tuscan text (in italics
inside brackets, or any italic run with a space or longer than 12 letters) are removed, so that no Tuscan stands on the Genoese side. Each chapter is aligned clause by clause
into chunks ending a sentence on both sides (fetch/_align.py), and a chunk is kept only if the two sides share
enough character trigrams and has a length ratio between 0.8 and 1.25 (the Genoese often shortens the
Tuscan).

    python fetch/fioreti_1465.py [<data>] [--download]

The Genoese is of the 15th century (lij, in the old spelling of the manuscript). clean=0, group = chapter.
"""
import functools, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_chunks

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = pathlib.Path(_args[0] if _args else pathlib.Path(__file__).resolve().parents[2] / "data") / "ligure" / "fioreti-1465"
INDEX = "Li fioreti de messê san Francescho"
MIN_DICE = 0.45


def api(wiki, **q):
    q.update(format="json", formatversion=2)
    time.sleep(1.1)
    req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def download():
    raw = D / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    f = raw / "fioreti.json.gz"
    out = json.loads(gzip.decompress(f.read_bytes())) if f.exists() else {}
    idx = api("lij", action="parse", page=INDEX, prop="wikitext")["parse"]["wikitext"]
    chapters = sorted({int(n) for n in re.findall(r"\[\[" + re.escape(INDEX) + r"/(\d+)\|", idx)})
    for n in chapters:
        if str(n) in out:
            continue  # resumable
        p = f"{INDEX}/{n}"
        wt = api("lij", action="parse", page=p, prop="wikitext")["parse"]["wikitext"]
        m = re.search(r"\[\[it:([^\]|]+)", wt)
        if not m:
            continue
        lij = api("lij", action="parse", page=p, prop="text")["parse"]["text"]
        it = api("it", action="parse", page=m[1], prop="text")["parse"]["text"]
        out[str(n)] = {"it_title": m[1], "lij": lij, "it": it}
        f.write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))


def body(s):
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<span[^>]*numeropagina.*?</span></span>|<sup.*?</sup>"
               r"|<s>.*?</s>|<div id=\"ws-data\".*?</div>|<ol class=\"references\".*?</ol>", " ", s, flags=re.S)
    return s


def genoese(s):
    s = body(s)
    s = re.sub(r"\[\s*<i>.*?</i>\s*\]|<i>\s*\[.*?\]\s*</i>", " ", s, flags=re.S)  # gaps filled from the Tuscan
    s = re.sub(r"<i>([^<]*)</i>", lambda m: m[1] if len(m[1]) <= 12 and " " not in m[1].strip() else " ", s)
    ps = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p))
        t = re.sub(r"\([^)]*\)", "", t).replace("[", "").replace("]", "").replace("*", "")
        t = " ".join(t.split())
        if t and not re.fullmatch(r"[\d\W]*", t):
            ps.append(re.sub(r"^\d+\.\s*", "", t))
    return " ".join(ps)


def tuscan(s):
    s = body(s)
    ps = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = " ".join(html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ").split())
        t = re.sub(r"\[p\.\s*\d+\w*\s*(modifica)?\]|\[\d+\]", " ", t)
        if t and not re.fullmatch(r"(?i)capitolo\s+\w+\.?|[\d\W]*", t):
            ps.append(" ".join(t.split()))
    return " ".join(ps)


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def main():
    if "--download" in sys.argv:
        download()
        return
    pages = json.loads(gzip.decompress((D / "raw" / "fioreti.json.gz").read_bytes()))
    rows = []
    for n, p in sorted(pages.items(), key=lambda kv: int(kv[0])):
        a, b = genoese(p["lij"]), tuscan(p["it"])
        if not a or not b:
            continue
        for x, y in align_chunks(a, b):
            if dice(x, y) >= MIN_DICE and 0.8 <= len(x) / len(y) <= 1.25:
                rows.append(("lij", x, "it", y, "", 0, f"cap{n}"))
    write(D, rows)


main()
