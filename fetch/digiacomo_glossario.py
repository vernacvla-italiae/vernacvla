"""The glossary of Salvatore Di Giacomo, Canzone e ariette nove (Napoli, Ricciardi, 1916), as transcribed and
proofread on nap.wikisource (Paggena:Canzone e Ariette nove.djvu/115-120): the Neapolitan words and phrases of
the poems with their Italian rendering ("Scetàteve!", "Svegliatevi!"; "Azzicco azzicco", "Vicino, vicino").
Public domain (Di Giacomo, 1860-1934); transcription CC BY-SA 4.0.

    python fetch/digiacomo_glossario.py <data> [--download]

The glossary is a wiki table "| ''Neapolitan'' || Italian"; the comment after a dash ("Punta - da pungere") and
the final full stop are dropped. clean=0, group = page.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php?"
PAGES = [f"Paggena:Canzone e Ariette nove.djvu/{n}" for n in range(115, 121)]


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    q = dict(action="query", titles="|".join(PAGES), prop="revisions", rvprop="content", rvslots="main",
             format="json", formatversion=2)
    d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                          timeout=120).read())
    pages = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"] if "revisions" in p}
    gzip.open(raw / "pages.json.gz", "wt", encoding="utf-8").write(json.dumps(pages, ensure_ascii=False))


def rows(pages):
    for title, text in sorted(pages.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[1])):
        for m in re.finditer(r"^\|\s*''(.+?)''\s*\|\|\s*(.+?)\s*$", text, re.M):
            nap = m[1].replace("’", "'").strip()
            it = re.split(r"\s+-\s+", m[2].replace("’", "'"))[0].strip(" .")
            it = re.sub(r"<[^>]+>|\{\{[^}]*\}\}|'''?", "", it).strip()
            if nap and it:
                yield ("nap", nap, "it", it, "", 0, title.rsplit("/", 1)[1])


def main():
    d = data_dir() / "napoletano" / "digiacomo-glossario"
    if "--download" in sys.argv:
        download(d / "raw")
    pages = json.loads(gzip.open(d / "raw" / "pages.json.gz", "rt", encoding="utf-8").read())
    write(d, rows(pages))


main()
