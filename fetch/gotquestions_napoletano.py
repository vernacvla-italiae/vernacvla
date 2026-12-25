"""The Neapolitan pages of GotQuestions.org (gotquestions.org/Napoletano), each aligned with the Italian article it
was translated from and with the English original it links (research use only, not redistributed; permission to be
requested from Got Questions Ministries).

    python fetch/gotquestions_napoletano.py <data> [--download]

The same reading as gotquestions_siciliano.py: the index lists the 9 Neapolitan pages; each page links its English
original, and the Italian article is the one of gotquestions.org/Italiano with the same title (ITALIAN; "e-ora" has
none). Paragraphs are aligned by length (Gale-Church), then the sentences inside each paragraph bead; beads above
cost 3, and beads whose sides cite different numbers (Bible verses), are left out, and so is a pivot page more than
1.3 times longer than the Neapolitan (rewritten since the translation). clean=0, group = Neapolitan page.
--download fetches the index and the pages into raw/ (gzipped JSON lines), one request a second.
"""
import gzip, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402
from gotquestions_siciliano import paragraphs, same_refs  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "gotquestions")
R = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.gotquestions.org/Napoletano/"
ITALIAN = {  # Neapolitan page: Italian page with the same title
    "A-via-ra-salvezza.html": "piano-salvezza.html", "Avit-etern.html": "Vita-Eterna.html",
    "Chi-e-Gesu-Cristo.html": "Gesu-Cristo.html", "Cre-nu-cristiano.html": "Chi-un-cristiano.html",
    "Ddio-esiste.html": "Dio-esiste.html", "Gesu-e-Ddio.html": "Gesu-e-Dio.html",
    "O-Salvatore-nuosto.html": "Salvatore-personale.html", "ricevere-o-perdon-e-Ddio.html": "Ricevere-Perdono-Dio.html",
}


def get(url):
    t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8", "replace")
    time.sleep(1)
    return t


def download():
    os.makedirs(R, exist_ok=True)
    pages = sorted(set(re.findall(r'href="([A-Za-z0-9-]+\.html)"', get(BASE))))
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "wt", encoding="utf-8") as f:
        for p in pages:
            nap = get(BASE + p)
            en = [u for u in re.findall(r'href="(https://www\.gotquestions\.org/[^"/]+\.html)"', nap)
                  if "Bible-Questions" not in u]
            o = {"page": p, "nap": nap, "en_url": en[0] if en else None, "en": get(en[0]) if en else None,
                 "it_url": None, "it": None}
            if p in ITALIAN:
                o["it_url"] = "https://www.gotquestions.org/Italiano/" + ITALIAN[p]
                o["it"] = get(o["it_url"])
            f.write(json.dumps(o, ensure_ascii=False) + "\n")


def pairs():
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            pn = paragraphs(o["nap"])
            for piv in ("it", "en"):
                if not o[piv]:
                    continue
                pp = paragraphs(o[piv])
                if sum(map(len, pp)) > 1.3 * sum(map(len, pn)):
                    print("skipped", o["page"], piv, file=sys.stderr)
                    continue
                for a, b in align_text(pn, pp, max_cost=3.0):
                    if same_refs(a, b):
                        yield ["nap", a, piv, b, "", "0", o["page"]]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, pairs()), "->", os.path.join(D, "pairs.tsv"))
