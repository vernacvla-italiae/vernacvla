"""Poems and short prose in Piedmontese and in the Lombard of Novara and the Cusio on pms.wikisource that carry an
Italian translation (mostly entries of the dialect poetry prizes of Moncrivello and "Piemont ch'a scriv"): the
Italian follows the poem on the same page with "/" between lines and "//" between stanzas, or is a subpage of a
prose text. Poems are aligned by line and cut into chunks of at most 4 lines that end at a stanza or a sentence end;
a poem whose line counts differ is aligned by stanza if the stanza counts agree. The prose texts with an Italian
subpage are not used: their paragraphs do not correspond one to one. A "translation" into standard Piedmontese, or one that is not Italian, is left out.
Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://pms.wikisource.org/w/api.php?"
SEARCH = ('insource:"Tradussion italian"', 'insource:"Traduzione italiana"', 'insource:"Tradussion an italian"',
          'insource:"Traduzione in italiano"', 'insource:"Tradussion"', 'insource:"Traduzione"')
LOMBARD = {"Noarèis", "Massranèis", "Giorgio Rava"}  # Novara, Massino Visconti, Crusinallo of Omegna
MARK = re.compile(r"'*\s*(Tradussion italian-a|Traduzione italiana|Tradussion an italian|Traduzione in italiano)\s*'*\s*:?", re.I)
IT = set("il lo della delle dello degli del nel nella sono non gli uno una questo questa quella dove come mio mia".split())
PMS = set("ël ëd ij dla dël nen ant an ch' coj ël l'é soa sò mè ëdcò".split())


def get(**q):
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(dict(q, format="json", formatversion=2)), headers=UA), timeout=120).read())


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    titles = set()
    for s in SEARCH:
        off = 0
        while off is not None:
            d = get(action="query", list="search", srsearch=s, srlimit=500, sroffset=off, srnamespace=0)
            titles |= {r["title"] for r in d["query"]["search"]}
            off = d.get("continue", {}).get("sroffset")
    titles, out = sorted(titles), {}
    for i in range(0, len(titles), 50):
        d = get(action="query", prop="revisions|categories", rvprop="content", rvslots="main", cllimit="max", titles="|".join(titles[i:i + 50]))
        for p in d["query"]["pages"]:
            out[p["title"]] = {"text": p["revisions"][0]["slots"]["main"]["content"],
                               "cats": [c["title"].split(":", 1)[1] for c in p.get("categories", [])]}
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))
    print(len(out), "pages", file=sys.stderr)


def clean(s):
    s = re.sub(r"<ref.*?</ref>|<[^>]+>|'{2,}|\(\d\)", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def is_italian(s):
    w = re.findall(r"[\wë']+", s.lower())
    i, p = sum(x in IT for x in w), sum(x in PMS for x in w)
    return i >= 3 and i > 2 * p


def poem_stanzas(block):
    out, cur = [], []
    for l in block.split("\n"):
        l = clean(l)
        if l:
            cur.append(l)
        elif cur:
            out.append(cur)
            cur = []
    return out + ([cur] if cur else [])


def italian_stanzas(s):
    """The Italian after the marker: a <poem> block, or one paragraph with / and //, after its title."""
    m = re.match(r"\s*<poem>(.*?)</poem>", s, flags=re.S)
    if m:
        st = poem_stanzas(m[1])
        return st[1:] if st and len(st[0]) <= 2 and len(st) > 1 and len(st[0][0]) < 40 else st  # title lines
    para = next((p for p in re.split(r"\n\s*\n", s) if p.strip() and "/" in p), "")
    para = clean(para.split("[[Categor")[0])
    para = re.sub(r"^(?:«[^»]*»|[^a-zà-ú/]{2,})\s*[-–]\s*|^\S[^/]{0,60}?\.\s*\([^)]*\)\s*", "", para)  # "TITOLO – "
    return [[l.strip() for l in st.split("/") if l.strip()] for st in para.split("//") if st.strip()]


def chunks(n, ends):
    """Line index ranges of at most 4 lines, ending where ends[i] is true or at the 4th line."""
    out, a = [], 0
    for i in range(n):
        if ends[i] or i - a == 3:
            out.append((a, i + 1))
            a = i + 1
    return out + ([(a, n)] if a < n else [])


def poem_pairs(dia, ita):
    D, I = [l for s in dia for l in s], [l for s in ita for l in s]
    if len(D) == len(I):
        last = {sum(len(s) for s in dia[:k + 1]) - 1 for k in range(len(dia))}
        ends = [i in last or bool(re.search(r"[.!?;:…»]$", D[i]) and re.search(r"[.!?;:…»]$", I[i])) for i in range(len(D))]
        return [(" ".join(D[a:b]), " ".join(I[a:b])) for a, b in chunks(len(D), ends)]
    if len(dia) == len(ita) and len(dia) > 1:
        return [(" ".join(a), " ".join(b)) for a, b in zip(dia, ita) if len(a) <= 6 and abs(len(a) - len(b)) <= 1]
    return []


def paragraphs(s):
    s = re.sub(r"(?s)^.*?\n----\n|\{\{[^{}]*\}\}|^==.*?==\s*$", "", s, flags=re.M)
    s = re.sub(r"</?poem>", "\n", s.split("[[Categor")[0])
    return [clean(p) for p in re.split(r"\n", s) if len(clean(p)) > 1 and not re.fullmatch(r"\W*", clean(p))]


def main():
    d = DATA / "piemontese/poesie-tradotte"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for title, p in sorted(pages.items()):
        author = title.split("/")[0]
        cats = set(p["cats"]) | {author}
        if "Poesìa" not in cats and "Pròsa" not in cats and "Tradussion italian-e" not in cats:
            continue
        lang = "lmo" if cats & LOMBARD else "pms"
        text = p["text"]
        m = MARK.search(text)
        sub = re.search(r"\[\[(" + re.escape(title) + r"/[^\]|]+)", text)
        prose = sub and sub[1] in pages and (not m or sub.start() - m.end() < 20)
        if m and "<poem>" in text[:m.start()] and not prose:  # a poem with its Italian below
            dia = poem_stanzas(re.search(r"<poem>(.*?)</poem>", text, flags=re.S)[1])
            ita = italian_stanzas(text[m.end():])
            if not is_italian(" ".join(l for s in ita for l in s)):
                print(title, "translation not in Italian: skipped", file=sys.stderr)
                continue
            got = poem_pairs(dia, ita)
            print(title, lang, len(got), "pairs", file=sys.stderr)
            rows += [(lang, a, "it", b, "", 0, title) for a, b in got]
        elif prose:  # prose with its Italian on a subpage
            a, b = paragraphs(text[:m.start()] if m else text), paragraphs(pages[sub[1]]["text"])
            a = [x for x in a if x != clean(sub[0])]
            # equal paragraph counts proved no guarantee (Ël can anàrchich is shifted): prose is only counted
            print(title, lang, "prose paragraphs", len(a), len(b), "not used", file=sys.stderr)
    write(d, rows)


if __name__ == "__main__":
    main()
