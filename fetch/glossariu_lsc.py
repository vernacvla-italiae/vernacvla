"""Italian terms of the administrative language with their Sardinian equivalents in the Limba Sarda
Comuna, from the Glossàriu isperimentale of the Regione Autonoma della Sardegna (2008), the glossary
that goes with the experimental norms for the written Sardinian of the regional administration
(DGR 16/14 of 18 April 2006), published on SardegnaCultura.

    python fetch/glossariu_lsc.py <data> [--download]

Each page has two columns, the Italian term and the Sardinian equivalents separated by commas
("abbandonare   abbandonare, lassare"). The words of each page are grouped into lines by height and
split into the two columns at the gap between them. An entry is kept only when its line holds
both columns and the lines around it do too, since a term or a list of equivalents that wraps on
two lines is printed with the other column centred between them; terms with a qualifier in
parentheses other than the part of speech ("abbassare (i prezzi)   imbaratire"), or with a
reflexive ending after a hyphen, are left out. Each Sardinian equivalent (up to 3) is a pair.
Single words and fixed phrases: clean=0, group = glossariu-<Italian term>.
"""
import gzip, json, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "glossariu-lsc")
RAW = os.path.join(D, "raw", "glossariu.jsonl.gz")
URL = ("https://web.archive.org/web/{ts}id_/"
       "http://www.sardegnacultura.it/documenti/7_108_20090205122945.pdf")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
WORDB = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">([^<]*)</word>')
PAGEB = re.compile(r"<page [^>]*>(.*?)</page>", re.S)


def unescape(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'"))


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    cdx = urllib.request.Request("https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 "7_108_20090205122945.pdf&filter=statuscode:200&limit=1&fl=timestamp",
                                 headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "g.pdf")
        req = urllib.request.Request(URL.format(ts=ts), headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        html = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True).stdout
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p, page in enumerate(PAGEB.findall(html), 1):
                for x0, y0, x1, w in WORDB.findall(page):
                    out.write(json.dumps([p, round(float(x0), 1), round(float(y0), 1), round(float(x1), 1),
                                          unescape(w)], ensure_ascii=False) + "\n")

LABEL = re.compile(r"\s*\((?:verbo|aggettivo|sostantivo|avverbio|preposizione|congiunzione|pronome|"
                   r"agg\.|sost\.|avv\.|s\.|v\.)\)\s*$")


def pages():
    words = {}
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        p, x0, y0, x1, w = json.loads(l)
        words.setdefault(p, []).append((y0, x0, x1, w))
    for p in sorted(words):
        lines = {}
        for y0, x0, x1, w in words[p]:
            key = next((k for k in lines if abs(k - y0) < 2), y0)
            lines.setdefault(key, []).append((x0, x1, w))
        out = []
        for y in sorted(lines):
            ws = sorted(lines[y])
            segs, cur = [], [ws[0]]
            for a, b in zip(ws, ws[1:]):
                if b[0] - a[1] > 20:
                    segs.append(cur)
                    cur = []
                cur.append(b)
            segs.append(cur)
            out.append([(s[0][0], " ".join(w for _, _, w in s)) for s in segs])
        left = min(s[0][0] for s in out) if out else 0
        res = []
        for segs in out:
            if len(segs) == 1 and segs[0][1].startswith("Glossàriu isperimentale"):
                continue
            ita = [t for x, t in segs if x < left + 60]
            srd = [t for x, t in segs if x >= left + 60]
            res.append((" ".join(ita), " ".join(srd)))
        yield p, res


def rows():
    for p, lines in pages():
        for i, (ita, srd) in enumerate(lines):
            if not ita or not srd:
                continue
            near = lines[max(i - 1, 0):i + 2]
            if any(not a or not b for a, b in near):            # a wrapped neighbour
                continue
            if srd.endswith(",") or ita.endswith(","):
                continue
            ita = LABEL.sub("", ita)
            if "(" in ita or "-" in ita or "GLOSS" in ita:
                continue
            alts = [a.strip() for a in re.split(r"[,/]", srd) if a.strip()][:3]
            for a in alts:
                if "(" in a or ")" in a:
                    continue
                yield "srd", a, "ita", ita, "", 0, f"glossariu-{ita}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
