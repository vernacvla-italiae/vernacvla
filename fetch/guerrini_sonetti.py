"""Glosses of the Sonetti romagnoli of Olindo Guerrini (Bologna, Zanichelli, 1920, posthumous, public domain), from
the proofread transcription on the multilingual Wikisource (pages "Page:Sonetti Romagnoli.djvu/..." of the category
Rumagnôl) -> emiliano/guerrini-sonetti (lang eml).

    python fetch/guerrini_sonetti.py [<data>] [--download]

The edition puts a footnote under the Romagnol words that a reader from outside Romagna would not know, written
"''word'': Italian" ("''zinzel'': zanzare", "''fura d' Porta'': suburbio", "''as barandlemmia'': ci
asseragliavamo"). A pair is the italic Romagnol span and the Italian after the colon, without the remarks in
brackets ("(vino paesano)", "[piccola di terra]") and the "qui, per:" or "esclamazione:" that open some glosses;
notes that are not glosses (the editor's remarks on a sonnet) are left out. Nearly every pair is a single word or a
short phrase, so the set teaches vocabulary and spelling rather than syntax. The transcription is proofread, but the
pairs are lexical, so they are marked as not clean; group is the page of the scan.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://wikisource.org/w/api.php?"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "guerrini-sonetti"
RAW = D / "raw" / "pages.json.gz"
PREFIX = "Sonetti Romagnoli.djvu/"


def download():
    pages, q = {}, dict(action="query", format="json", formatversion=2, generator="allpages", gapnamespace=104,
                        gapprefix=PREFIX, gaplimit=50, prop="revisions", rvprop="content", rvslots="main")
    while True:
        time.sleep(1.1)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                              timeout=120).read())
        for p in d.get("query", {}).get("pages", []):
            if p.get("revisions"):
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        q.update(d["continue"])
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False, sort_keys=True).encode()))


NOTE = re.compile(r"^''(.+?):?''\s*(?:-\s*)?:?\s*(.+)$", re.S)
OPEN = re.compile(r"^(?:\(esclamazione\)|\[esclamazione\]|esclamazione|qui,? per|qui|figur\.)\s*:?\s*", re.I)


def gloss(note):
    note = " ".join(note.replace("’", "'").split())
    m = NOTE.match(note)
    if not m or len(note) > 90:
        return None
    rgn, it = m[1].strip(" :"), m[2]
    it = OPEN.sub("", it.strip())
    it = re.sub(r"\s*[(\[][^)\]]*[)\]]", "", it).strip(" .,;:")
    rgn = rgn.strip(" .")
    if not it or not rgn or "...." in rgn or re.search(r"\d|cfr|vedi", it, re.I):
        return None
    return rgn, it


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for title in sorted(pages, key=lambda t: int(t.rsplit("/", 1)[1])):
        for note in re.findall(r"<ref[^>]*>(.*?)</ref>", pages[title], re.S):
            g = gloss(note)
            if g:
                rows.append(("eml", g[0], "it", g[1], "", 0, "p" + title.rsplit("/", 1)[1]))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
