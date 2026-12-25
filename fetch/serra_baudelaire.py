"""Baudelaire, Les Fleurs du mal, in the Piedmontese verse translation of Rino Serra ("Le fior dël
mal", pms.wikisource, CC BY-SA 4.0), aligned stanza by stanza with the French of the 1868 edition
(fr.wikisource, Index "Baudelaire Les Fleurs du Mal.djvu", proofread).

    python fetch/serra_baudelaire.py <data> [--download]

Serra's numbering follows no single edition, so every Piedmontese poem is matched with the French
poem that has the same number of lines and the most character trigrams in common with it (proper
names, cognates), if it is clearly ahead of the second best; a French poem claimed by two
Piedmontese pages goes to the closer one. Stanzas are paired in order when both
poems have as many stanzas; otherwise, if the line counts agree, the Piedmontese lines are cut where
the French stanzas end. Other poems are left out.
--download fetches the wikitext of the Piedmontese pages and of the French djvu pages (batches of
50, one request a second) into raw/.
"""
import gzip, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "serra-baudelaire")
RAW = os.path.join(D, "raw", "pages.json.gz")
IDX = "Baudelaire Les Fleurs du Mal.djvu"


def query(base, **params):
    url = base + "?" + urllib.parse.urlencode(dict(params, action="query", format="json", formatversion=2))
    r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))
    time.sleep(1)
    return r


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    pms, cont = {}, {}
    while True:
        r = query("https://pms.wikisource.org/w/api.php", generator="allpages", gapnamespace=0, gaplimit=50,
                  gapprefix="Rino Serra/Le fior dël mal/", prop="revisions", rvprop="content", rvslots="main", **cont)
        for p in r.get("query", {}).get("pages", []):
            if "revisions" in p:
                pms[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in r:
            break
        cont = r["continue"]
    fr = {}
    for a in range(1, 420, 50):
        titles = "|".join(f"Page:{IDX}/{i}" for i in range(a, a + 50))
        for p in query("https://fr.wikisource.org/w/api.php", prop="revisions", rvprop="content", rvslots="main",
                       titles=titles)["query"]["pages"]:
            if "revisions" in p:
                fr[int(p["title"].rsplit("/", 1)[1])] = p["revisions"][0]["slots"]["main"]["content"]
    json.dump({"pms": pms, "fr": fr}, gzip.open(RAW, "wt", encoding="utf-8"), ensure_ascii=False)

data = json.load(gzip.open(RAW, "rt", encoding="utf-8"))


def lines_of(block):
    block = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>", "", block, flags=re.S)
    block = re.sub(r"\{\{em\|[^{}]*\}\}", "", block)                 # indentation
    block = re.sub(r"\{\{(?:d|c|sc|g|lang\|\w+|corr\|[^|}]*|s|roi)\|([^{}]*)\}\}", r"\1", block)
    block = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'''|''", "", block)
    return [re.sub(r"\s+", " ", l.replace("’", "'")).strip().lstrip(":").strip() for l in block.split("\n")]


def stanzas(lines):
    out, cur = [], []
    for l in lines + [""]:
        if l and not re.fullmatch(r"[\W\d_IVXLC]*", l):
            cur.append(l)
        elif cur and not l:
            out.append(cur)
            cur = []
    return out


def poem_tags(text):
    """{{Poem|lines|xx}} (braces counted, a final short option dropped) -> <poem>lines</poem>."""
    out, k = [], 0
    while True:
        a = text.find("{{Poem|", k)
        if a < 0:
            return "".join(out) + text[k:]
        depth, j = 0, a
        while j < len(text):
            if text.startswith("{{", j):
                depth, j = depth + 1, j + 2
            elif text.startswith("}}", j):
                depth, j = depth - 1, j + 2
                if depth == 0:
                    break
            else:
                j += 1
        body = re.sub(r"\|\w{0,4}$", "", text[a + 7:j - 2].rstrip())
        out += [text[k:a], "<poem>", body, "</poem>"]
        k = j


def french():
    poems, cur = [], None
    for i in sorted(data["fr"], key=int):
        text = re.sub(r"<noinclude>.*?</noinclude>", "", data["fr"][i], flags=re.S)
        text = poem_tags(text)
        for tok in re.split(r"(\{\{[tT][2-3]\|[^{}]*\}\}|<poem[^>]*>.*?</poem>)", text, flags=re.S):
            if re.match(r"\{\{[tT]3\|", tok):
                cur = {"title": tok, "lines": []}
                poems.append(cur)
            elif re.match(r"\{\{[tT]2\|", tok):
                cur = None
            elif cur is not None and tok.startswith("<poem"):
                body = re.sub(r"^<poem[^>]*>|</poem>$", "", tok)
                cur["lines"] += lines_of(body) + [""]
    return [(p["title"], stanzas(p["lines"])) for p in poems if p["lines"]]


def piedmontese():
    out = []
    for t, w in data["pms"].items():
        body = "\n\n".join(re.findall(r"<poem>(.*?)</poem>", w, flags=re.S))
        st = stanzas(lines_of(body))
        if st:
            out.append((t, st))
    return out


def grams(st):
    s = unicodedata.normalize("NFD", " ".join(l for x in st for l in x).lower())
    s = re.sub(r"[^a-z ]", "", s)
    return Counter(s[i:i + 3] for i in range(len(s) - 2))


def sim(a, b):
    return 2 * sum((a & b).values()) / max(1, sum(a.values()) + sum(b.values()))


FR, PMS = french(), piedmontese()
PMS_T = {t: (re.findall(r"==\s*(.*?)\s*==", w) or [""])[0] for t, w in data["pms"].items()}
fg = [grams(st) for _, st in FR]
best = {}                                            # French poem -> (similarity, Piedmontese poem)
for title, st in sorted(PMS):
    n = sum(map(len, st))
    g = grams(st)
    cands = sorted(((sim(g, fg[k]), k) for k, (_, fs) in enumerate(FR) if sum(map(len, fs)) == n), reverse=True)
    if not cands or cands[0][0] < 0.25 or (len(cands) > 1 and cands[0][0] < cands[1][0] * 1.08):
        continue
    s0, k0 = cands[0]
    if k0 not in best or s0 > best[k0][0]:           # one Piedmontese poem per French poem
        best[k0] = (s0, title, st)
rows, used = [], 0
for k0, (s0, title, st) in sorted(best.items(), key=lambda x: x[1][1]):
    fs = FR[k0][1]
    if len(fs) == len(st):
        pairs = [(" ".join(a), " ".join(b)) for a, b in zip(st, fs)]
    else:
        flat, pairs, k = [l for x in st for l in x], [], 0
        for b in fs:
            pairs.append((" ".join(flat[k:k + len(b)]), " ".join(b)))
            k += len(b)
    used += 1
    if "--titles" in sys.argv:
        print(title.rsplit("/", 1)[1], "|", PMS_T.get(title, ""), "|", FR[k0][0], file=sys.stderr)
    grp = "fior-" + title.rsplit("/", 1)[1][:3]
    rows += [("pms", a, "fr", b, "", 0, grp) for a, b in pairs]
print(len(PMS), "Piedmontese poems,", len(FR), "French,", used, "matched", file=sys.stderr)
write(D, rows)
