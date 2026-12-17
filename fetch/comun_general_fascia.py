"""Comun general de Fascia (comungeneraldefascia.tn.it, an OpenCity site of the Comunità di valle of Val di
Fassa): the contents that have a Fascian Ladin translation (lad-IT) beside the Italian (ita-IT), read from the
site's open-data API (/api/opendata/v2/, allowed by robots.txt); owner Comun general de Fascia, no license
stated, research use only.

    python fetch/comun_general_fascia.py <data> [--download]

The API search returns every object with the fields of all its languages, 100 at a time (34 pages, gzipped
in raw/ so the download resumes). For each object with both languages each text field is compared: fields
that are equal, addresses, e-mails, dates, numbers and links are skipped; HTML fields are split into
paragraphs and list items, paired one to one when both sides have as many, otherwise by the length-based
aligner. A Ladin side with Italian function words (an untranslated copy) is dropped. clean=0, group =
class and object id.
"""
import gzip, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "comun-general-fascia")
R = os.path.join(D, "raw")
API = "https://www.comungeneraldefascia.tn.it/api/opendata/v2/content/search/"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SKIP_FIELD = re.compile(r"mail|indirizzo|localita|telefon|fax|url|link|sito|data|orari|fonte|codice|cap$|"
                        r"iban|piva|partita|cf$|coord|geo|immagin|image|file|allegat|ruolo_comunita", re.I)
JUNK = re.compile(r"@|https?:|www\.|\btel\b|\bfax\b|\bcell\b|\bp\.\s?iva\b", re.I)
ITALIAN = re.compile(r"\b(?:il|della|delle|degli|dello|nella|nelle|alla|alle|dalla|sulla|gli|sono|anni|questo|"
                     r"per il|che sono|viene|essere)\b", re.I)


def download():
    os.makedirs(R, exist_ok=True)
    off, total = 0, 1
    while off < total:
        f = os.path.join(R, "p%05d.json.gz" % off)
        if os.path.exists(f):
            d = json.load(gzip.open(f, "rt", encoding="utf-8"))
        else:
            time.sleep(1.1)
            req = urllib.request.Request(API + "limit+100+offset+%d" % off, headers=UA)
            d = json.load(urllib.request.urlopen(req, timeout=120))
            json.dump(d, gzip.open(f, "wt", encoding="utf-8"), ensure_ascii=False)
        total, off = d["totalCount"], off + 100


def blocks(x):
    """Paragraphs and list items of an HTML (or plain) field, as text."""
    x = re.sub(r"<(script|style)\b.*?</\1>", "", x, flags=re.S)
    out = []
    for p in re.split(r"</?(?:p|h[1-6]|li|div|br|td|tr|ul|ol)\b[^>]*>|\n\s*\n", x):
        p = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p))).strip(" -–•")
        if sum(c.isalpha() for c in p) >= 3:
            out.append(p)
    return out


def plausible(a, b):
    """Same numbers on both sides, and for longer segments some shared 4-letter stems."""
    if sorted(re.findall(r"\d+", a)) != sorted(re.findall(r"\d+", b)):
        return False
    pa, pb = ({w[:4] for w in re.findall(r"\w+", s.lower()) if len(w) >= 3} for s in (a, b))
    return min(len(pa), len(pb)) < 5 or len(pa & pb) / len(pa | pb) >= 0.08


def rows():
    italian = set()
    objs = []
    for fn in sorted(os.listdir(R)):
        for h in json.load(gzip.open(os.path.join(R, fn), "rt", encoding="utf-8"))["searchHits"]:
            d = h["data"]
            for v in d.get("ita-IT", {}).values():
                if isinstance(v, str):
                    italian.update(blocks(v))
            if "lad-IT" in d and "ita-IT" in d:
                objs.append(("%s/%s" % (h["metadata"]["classIdentifier"], h["metadata"]["id"]), d))
    for group, d in objs:
        for k, vi in d["ita-IT"].items():
            vl = d["lad-IT"].get(k)
            if SKIP_FIELD.search(k) or not isinstance(vi, str) or not isinstance(vl, str):
                continue
            bi, bl = blocks(vi), blocks(vl)
            if not bi or not bl or bi == bl:
                continue
            pairs = zip(bl, bi) if len(bl) == len(bi) else align_text(bl, bi)
            for x, y in pairs:
                if x == y or x in italian or ITALIAN.search(x) or JUNK.search(x + " " + y):
                    continue
                if plausible(x, y):
                    yield ["lld_fassan", x, "it", y, "", 0, group]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
