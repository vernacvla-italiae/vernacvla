"""News and pages of the Provincia autonoma di Bolzano (news.provincia.bz.it, press agency USP/LPA) written in Ladin
(Val Badia or Gherdëina), each paired with the Italian variant of the same content item; public body, no license
stated, research use only.

    python fetch/provincia_bz_ladin.py <data> [--download]

The site is fed by the public Kontent.ai delivery API of the Province: --download lists every item whose language
variant is really Ladin (system.language=lld, not the German fallback) and then the Italian variant of the same items
(system.language=it), 100 a request, one request a second, into raw/lld.json.gz and raw/it.json.gz. Each text element
(title, subtitle, body...) is split into paragraphs; an element is paired paragraph by paragraph only when the two
variants have the same number of paragraphs, and the opening dateline "BALSAN (USP)." is dropped. A pair is
kept only when both sides carry the same numbers and neither is German (the Ladin variants keep some German
paragraphs), author initials ("red/dl"), or an e-mail address. The variety is
guessed per item from the spelling: ü/ö and the article "le" give Val Badia (lld), the article "l" and the verb "ie"
give Gherdëina (lld_gherd); items that match neither are left out. clean=0, group = item id.
"""
import gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://deliver.kontent.ai/c1c45d5a-c794-01a3-3c24-89f77bf8cab4/items"
D = data_dir() / "ladino" / "provincia-bz-usp"
RAW = D / "raw"
TEXT = ("title", "short_title", "subtitle", "short_text", "normal_text", "long_text", "text", "headline", "lead",
        "description", "content", "teaser", "metadata__meta_title", "metadata__meta_description")


def get(url):
    time.sleep(1)
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())


def items(query):
    out, skip = [], 0
    while True:
        d = get(API + query + "&depth=0&limit=100&skip=%d" % skip)
        out += d["items"]
        if not d["pagination"]["next_page"]:
            return out
        skip += 100


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    lld = items("?language=lld&system.language=lld")
    json.dump(lld, gzip.open(RAW / "lld.json.gz", "wt", encoding="utf-8"), ensure_ascii=False)
    ids, it = [x["system"]["id"] for x in lld], []
    for i in range(0, len(ids), 50):
        it += items("?language=it&system.language=it&system.id[in]=" + ",".join(ids[i:i + 50]))
    json.dump(it, gzip.open(RAW / "it.json.gz", "wt", encoding="utf-8"), ensure_ascii=False)
    print(len(lld), "Ladin items,", len(it), "Italian variants", file=sys.stderr)


def paras(v):
    """Paragraphs of a text or rich-text element value."""
    if not isinstance(v, str):
        return []
    v = re.sub(r"(?s)<object[^>]*>.*?</object>", " ", v)
    ps = re.split(r"</p>|</li>|</h\d>|<br\s*/?>", v)
    ps = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p))).strip() for p in ps]
    ps = [p for p in ps if p]
    if ps and re.fullmatch(r"[A-ZÀ-ÖØ-Ý'’/\s-]+\s*\((?:USP|LPA|ASP)\)\.?", ps[0]):
        ps = ps[1:]  # dateline alone in its paragraph
    return [re.sub(r"^[A-ZÀ-ÖØ-Ý'’/\s-]{3,}\s*\((?:USP|LPA|ASP)\)\.?\s*", "", p) for p in ps]


def variety(text):
    t = " " + text.lower() + " "
    bad = len(re.findall(r"[üö]", t)) + 2 * len(re.findall(r"\sle\s", t)) + len(re.findall(r"\schësc\s|\sporchi\s", t))
    gar = 2 * len(re.findall(r"\sl\s", t)) + 2 * len(re.findall(r"\sie\s", t)) + len(re.findall(r"\snscë\s|\sl'", t))
    if bad >= 3 and bad > 2 * gar:
        return "lld"
    if gar >= 3 and gar > 2 * bad:
        return "lld_gherd"
    return None


GERMAN = re.compile(r"\b(?:und|der|die|das|des|dem|den|zur|zum|mit|für|ist|sind|wird|werden|von|auf|nicht|sich|bei|ein|"
                    r"eine|einer|im|Südtirol)\b|\b[A-ZÄÖÜ]\w+(?:ung|keit|heit|schaft|leiter|teur|geber|verband)\b|[äß]")


LADIN = re.compile(r"\b(?:y|dl|dla|dles|di|de|da|le|la|les|l|i|por|per|cun|te|tl|tla|é|ie|á|à|chësc|chësta|che|n|na)\b")


def stems(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return {w[:4] for w in re.findall(r"[a-z]{4,}", "".join(c for c in s if not unicodedata.combining(c)))}


def good(p, q):
    """Both sides prose in their language, the same numbers, no author initials, addresses or e-mails."""
    if GERMAN.search(p) or GERMAN.search(q) or "@" in p + q or len(p.split()) < 3:
        return False
    if re.fullmatch(r"[\w.]{1,5}(?:/[\w.]{1,5})+", p) or re.fullmatch(r"[\w.]{1,5}(?:/[\w.]{1,5})+", q):
        return False
    if not LADIN.search(p) or sorted(re.findall(r"\d+", p)) != sorted(re.findall(r"\d+", q)):
        return False
    a, b = stems(p), stems(q)  # the Ladin of a news is often rewritten, not translated: ask for shared stems
    return len(a & b) >= 0.2 * min(len(a), len(b))


def rows():
    lld = json.load(gzip.open(RAW / "lld.json.gz", "rt", encoding="utf-8"))
    it = {x["system"]["id"]: x for x in json.load(gzip.open(RAW / "it.json.gz", "rt", encoding="utf-8"))}
    for x in lld:
        y = it.get(x["system"]["id"])
        if not y:
            continue
        els = [(k, paras(v.get("value")), paras(y["elements"].get(k, {}).get("value")))
               for k, v in x["elements"].items() if v.get("type") in ("text", "rich_text")]
        code = variety(" ".join(" ".join(a) for _, a, _ in els))
        if not code:
            continue
        seen = set()
        for k, a, b in els:
            if len(a) != len(b):
                continue
            for p, q in zip(a, b):
                if (p, q) not in seen and good(p, q):
                    seen.add((p, q))
                    yield code, p, "it", q, "", 0, x["system"]["id"][:8]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    else:
        write(D, rows())
