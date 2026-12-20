"""The Sicilian pages of GotQuestions.org (gotquestions.org/Sicilianu), each aligned with the English article it
translates (research use only, not redistributed; permission to be requested from Got Questions
Ministries).

    python fetch/gotquestions_siciliano.py <data> [--download]

The index lists the Sicilian pages; each page links the English original (the only gotquestions.org
link in the article that is neither a Sicilianu page nor a share link). The paragraphs of the article
(blocks of more than 40 characters after the title, up to the resources and related questions; the section
headings of the newer English pages are left out) are aligned by length (Gale-Church), then the sentences
inside each paragraph bead; beads above cost 3, and beads whose sides cite different numbers (Bible verses:
"Rumani 3:23" / "Romans 3:23"), are left out; so is a page whose English is more than 1.3 times longer
than its Sicilian (Does God exist?, rewritten in English after the translation).
--download fetches the index and the page pairs into raw/ (gzipped HTML), one request a second.
clean=0, group = Sicilian page. The pages of gotquestions.org/sardu are not used: their language is Gallurese
or Corsican ("Ghjesu hè Diu?"), not Sardinian.
"""
import gzip, html, json, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import align_text  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "siciliano", "gotquestions")
R = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.gotquestions.org/Sicilianu/"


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
        out.append({"page": p, "en_url": en_links[0], "scn": vec, "en": get(en_links[0])})
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "wt", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")


def paragraphs(page):
    """The text blocks of the article: block tags only split, the tail (resources, related questions) is cut,
    and the section headings added to the newer English pages ("Is Jesus God? — ...") are left out."""
    s = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    m = re.search(r"<h1\b.*?</h1>(.*)", s, flags=re.S)          # the article starts after the title
    s = m.group(1) if m else s
    s = re.sub(r"(?i)<(?:/?p|/?div|/?h\d|/?li|br\s*/?|/?blockquote)\b[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    out = []
    for l in s.split("\n"):
        l = " ".join(l.split())
        if re.match(r"(?i)(recommended resource|related|get our question|return to|subscribe to)", l):
            break
        if " — " in l or not re.search(r"[.!?:;”\"')]$", l):
            continue
        if len(l) > 40 and "Copyright" not in l and "GotQuestions" not in l and "Got Questions" not in l:
            out.append(l)
    return out


def same_refs(a, b):
    """Both sides cite the same numbers (verses, chapters), or neither cites any."""
    return sorted(re.findall(r"\d+", a)) == sorted(re.findall(r"\d+", b))


def pairs():
    with gzip.open(os.path.join(R, "pages.jsonl.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            pv, pe = paragraphs(o["scn"]), paragraphs(o["en"])
            if sum(map(len, pe)) > 1.3 * sum(map(len, pv)):   # the English was rewritten since (Does God exist?)
                continue
            for a, b in align_text(pv, pe, max_cost=3.0):
                if same_refs(a, b):
                    yield ["scn", a, "en", b, "", "0", o["page"]]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
