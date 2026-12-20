"""The Venetian pages of GotQuestions.org (gotquestions.org/Veneto), each aligned with the English article it
translates (research use only, not redistributed; permission to be requested from Got Questions
Ministries).

    python fetch/gotquestions_veneto.py <data> [--download]

The index lists the Venetian pages; each page links the English original (the only gotquestions.org
link in the article that is neither a Veneto page nor a share link). The paragraphs of the article
(text blocks of more than 40 characters, without the title, navigation and footer) are aligned by
length (Gale-Church), then the sentences inside each paragraph bead; beads above cost 3 are left out.
--download fetches the index and the page pairs into raw/ (gzipped HTML), one request a second.
clean=0, group = Venetian page.
"""
import gzip, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "veneto", "gotquestions")
R = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.gotquestions.org/Veneto/"


def get(url):
    t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8", "replace")
    time.sleep(1)
    return t


def download():
    os.makedirs(R, exist_ok=True)
    index = get(BASE)
    pages = sorted(set(re.findall(r'href="([A-Za-z0-9-]+\.html)"', index)))
    out = []
    for p in pages:
        vec = get(BASE + p)
        en_links = [u for u in re.findall(r'href="(https://www\.gotquestions\.org/[^"/]+\.html)"', vec)
                    if "Bible-Questions" not in u]
        if not en_links:
            continue
        out.append({"page": p, "en_url": en_links[0], "vec": vec, "en": get(en_links[0])})
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "wt", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")


def paragraphs(page):
    s = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    m = re.search(r"<h1\b.*?</h1>(.*)", s, flags=re.S)          # the article starts after the title
    s = m.group(1) if m else s
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", s))
    out = []
    for l in s.split("\n"):
        l = " ".join(l.split())
        if len(l) > 40 and "Copyright" not in l and "GotQuestions" not in l and "Got Questions" not in l:
            out.append(l)
    return out


def pairs():
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            pv, pe = paragraphs(o["vec"]), paragraphs(o["en"])
            for a, b in align_text(pv, pe, max_cost=3.0):
                yield ["vec", a, "en", b, "", "0", o["page"]]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
