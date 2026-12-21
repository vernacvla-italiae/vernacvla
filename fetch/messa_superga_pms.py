"""The Ordinary of the Mass celebrated in Piedmontese at Superga (2016), printed in Piedmontese, French
and Italian, as transcribed on pms.wikisource ("Ordinari dla Santa Mëssa (Superga 2016)"); CC BY-SA 4.0.

    python fetch/messa_superga_pms.py <data> [--download]

The page has the three versions one after the other, a run of Piedmontese paragraphs, then the French,
then the Italian, and some parts as three-column tables (Piedmontese | French | Italian). Each table row
gives a pair; for the runs, each paragraph is labelled Piedmontese, French or Italian by its function
words and letters (ë, ò, "a l'", "ij" for Piedmontese; "le", "nous", "est", "qui" for French; "il",
"della", "che", "non" for Italian), and a Piedmontese run is paired paragraph by paragraph with the
next Italian run only when the two runs have as many paragraphs and the lengths of each pair agree
(ratio 0.6 to 1.6) and share at least 30% of their word beginnings. Page numbers, Bible
references, headings and paragraphs broken by the page layout of the print (an Italian or French run
with a different count) are left out. clean=0, group = the
running number of the run.
"""
import gzip, os, re, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write

D = data_dir() / "piemontese" / "messa-superga"
RAW = D / "raw" / "ordinari.wiki.gz"
TITLE = "Ordinari dla Santa Mëssa"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://pms.wikisource.org/w/index.php?title={urllib.parse.quote(TITLE.replace(' ', '_'))}&action=raw"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()))


def clean(s):
    s = re.sub(r"<ref>.*?</ref>|<[^>]+>|'''?|''", "", s)
    s = re.sub(r"(\w)- (\w)", r"\1\2", s)          # words cut by the print layout ("preghie- ra")
    return " ".join(s.replace("\u2019", "'").split())


PMS = re.compile(r"[ëò]|\b(?:a l'|l'é|ij|ëd|dla|dël|nòst|ch'a|i son|an|ant|nen|mè|sò|tò|soa|toa|De)\b", re.I)
FRA = re.compile(r"(?i)\b(?:le|les|nous|vous|est|qui|dans|du|des|et|pour|avec|toi|ton|ta|notre|Dieu|Seigneur)\b|[ûœ]|é\w*s\b")
ITA = re.compile(r"\b(?:il|della|dello|degli|che|non|nel|nella|per|con|noi|voi|tuo|tua|nostro|Dio|Signore|è|ed|sia)\b")


def stems(s):
    return {w[:3] for w in re.findall(r"\w{4,}", s.lower().replace("ë", "e"))}


def related(a, b):
    """The two sides share enough word beginnings (De/Dio, misericòrdia/misericordia)."""
    sa, sb = stems(a), stems(b)
    return len(sa & sb) >= 0.3 * min(len(sa), len(sb))


def lang(p):
    w = len(p.split())
    s = {"pms": len(PMS.findall(p)) * 1.5, "fr": len(FRA.findall(p)), "it": len(ITA.findall(p))}
    best = max(s, key=s.get)
    top = sorted(s.values())
    return best if w >= 3 and top[-1] >= 2 and top[-1] >= 1.5 * top[-2] else None


text = gzip.decompress(RAW.read_bytes()).decode("utf-8")
rows = []
# three-column tables: |pms |fr |it
for t in re.findall(r"\{\|.*?\|\}", text, re.S):
    for row in t.split("|-"):
        cells = [clean(c) for c in re.findall(r"^\|(?!\})(.*)$", row, re.M)]
        cells = [c for c in cells if c and not c.startswith("class=")]
        if len(cells) == 3 and lang(cells[0] + " " + cells[0]) != "fr":
            rows.append(("pms", cells[0], "it", cells[2], "", 0, "table"))
text = re.sub(r"\{\|.*?\|\}", "\n\n", text, flags=re.S)
paras = [clean(p) for p in re.split(r"\n\s*\n|</?poem>", text)]
labels = [(lang(p), p) for p in paras if p and not re.fullmatch(r"\d+|\[.*|=.*|.*\|.*", p)]
# runs of consecutive paragraphs of one language
runs = []
for l, p in labels:
    if runs and runs[-1][0] == l:
        runs[-1][1].append(p)
    else:
        runs.append((l, [p]))
n = 0
for i, (l, ps) in enumerate(runs):
    if l != "pms":
        continue
    nxt = next((r for r in runs[i + 1:i + 4] if r[0] == "it"), None)
    if not nxt or len(nxt[1]) != len(ps):
        continue
    n += 1
    pairs = list(zip(ps, nxt[1]))
    if all(0.6 <= len(a) / len(b) <= 1.6 and related(a, b) for a, b in pairs):
        rows.extend(("pms", a, "it", b, "", 0, f"run{n}") for a, b in pairs)
D.mkdir(parents=True, exist_ok=True)
write(D, rows)
