"""Bersntoler Beirterpònk, the Mòcheno - Italian - German word database of the Bersntoler Kulturinstitut /
Istituto Mòcheno (beirterponk.bersntol.it, formerly kib.ladintal.it; printed as S kloa' bersntoler
beirterpuach, 2009; research use only, permission to be requested).

    python fetch/beirterponk.py <data> [--download]

The site runs on the same platform as DILF (fetch/dilf.py). The Mòcheno headwords (LANG_ID=13) of a
prefix come from partSearchResults.jsp and partVerticalSliderJSON.jsp (SEARCH_ALL=yes, same session),
and an entry comes as JSON from partXmlResultJSON.jsp; in its xmlLexeme every <SENSO> has an Italian
(<DESCRIZIONE_SE LANG_ID="1">) and a German (LANG_ID="11") equivalent of the headword
("castigarn" / "castigare" / "strafen"), and a few entries have phrases (<FRASEOLOGIA>, Mòcheno
<FORMA_FR> with Italian and German <FORMA_TR>, read the same way). Each Mòcheno form is paired with the
Italian and with the German of the same sense: word pairs of a dictionary, clean=0, group = headword.
--download is resumable (raw/lists/*.json.gz and raw/entries.jsonl.gz, gzipped), one request a second.
"""
import gzip, html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "mocheno", "beirterponk")
R = os.path.join(D, "raw")
ENTRIES = os.path.join(R, "entries.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
B = "https://beirterponk.bersntol.it/applications/dictionary/frontend/site_lsi_free/local/parts/"
ENTRY = re.compile(r"partXmlResultJSON\.jsp\?[^']*?_VP_OBJ_ID=(\d+)&LANGUAGE_ID=13&DICT_TYPE=TYPE_1_IN"
                   r"&SYNTHETIC_HOMO=(\d+)[^']*', '((?:[^'\\]|\\.)*)'")
LETTERS = "abcdefghijklmnopqrstuvwxyzàèéìòù'"
PIVOT = {"1": "it", "11": "de"}
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(url, post=False):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=UA, data=b"" if post else None)
            data = opener.open(req, timeout=120).read()
            time.sleep(1)
            return data.decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                sys.exit(f"{url}: HTTP {e.code}, stopping")
            time.sleep(30 * (attempt + 1))
        except OSError:
            time.sleep(30 * (attempt + 1))
    sys.exit(f"{url}: too many errors, run again later")


def save(path, obj):
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def entry_list(prefix):
    """({id: headword} or None when the rest of the list is refused, first page)."""
    q = ("DICTIONARY_TYPE=TYPE_1_IN&LANG_ID=13&LANG_IN_ID=13&IS_VERB_SCHEMA=undefined&SEARCH_TEXT="
         + urllib.parse.quote(prefix) + "*&TAB_BAR_WAS_OPEN=false")
    first = get(B + "partSearchResults.jsp?" + q)
    found = {m[1]: m[3] for m in ENTRY.finditer(first)}
    v = re.findall(r"partVerticalSliderJSON\.jsp\?_VP_V_ID=(\d+)", first)
    if v and found:
        rest = get(B + f"partVerticalSliderJSON.jsp?_VP_V_ID={v[-1]}&{q}&PAGE_NUMBER=1&INDEX_START=0&SEARCH_ALL=yes")
        if not rest.lstrip().startswith("{"):
            return None, found
        found.update({m[1]: m[3] for m in ENTRY.finditer(json.loads(rest)["appendHtml"])})
    return found, found


def collect(prefix):
    found, first = entry_list(prefix)
    if found is not None:
        return found
    if len(prefix) >= 3:
        print(f"{prefix}*: list refused, first page only", file=sys.stderr)
        return first
    out = dict(first)
    for c in LETTERS:
        out.update(collect(prefix + c))
    return out


def download():
    os.makedirs(os.path.join(R, "lists"), exist_ok=True)
    ids = {}
    for letter in LETTERS:
        f = os.path.join(R, "lists", f"{ord(letter)}.json.gz")
        if not os.path.exists(f):
            save(f, collect(letter))
        ids.update(load(f))
    print(len(ids), "entries", file=sys.stderr)
    have = {e["id"] for e in entries()}
    todo = [i for i in sorted(ids, key=int) if i not in have]
    for n, i in enumerate(todo):
        page = get(B + f"partXmlResultJSON.jsp?_VP_OBJ_ID={i}&LANGUAGE_ID=13&DICT_TYPE=TYPE_1_IN"
                       "&SYNTHETIC_HOMO=0&FROM_PREVIEW=no", post=True)
        try:
            xml = json.loads(page).get("xmlLexeme", "")
        except ValueError:
            xml = None                                       # refused by the server
        with gzip.open(ENTRIES, "at", encoding="utf-8") as f:
            f.write(json.dumps({"id": i, "head": ids[i], "xml": xml}, ensure_ascii=False) + "\n")
        if n % 200 == 0:
            print(f"{n}/{len(todo)}", file=sys.stderr)


def entries():
    if not os.path.exists(ENTRIES):
        return
    with gzip.open(ENTRIES, "rt", encoding="utf-8") as f:
        try:
            for line in f:
                if line.endswith("\n"):
                    yield json.loads(line)
        except (EOFError, gzip.BadGzipFile):
            pass


def text(s):
    s = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", s)
    s = re.sub(r"<(USO_TR|MORFOLOGIA_TR|NOTA[A-Z_]*)\b[^>]*>.*?</\1>", " ", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return " ".join(s.split()).strip(" ,;")


def pairs():
    for e in entries():
        if not e["xml"]:
            continue
        x = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", e["xml"])
        head = re.sub(r"\\(.)", r"\1", e["head"])
        lemma = re.search(r"<FORMA_FOR_SEARCHING_LE>(.*?)</FORMA_FOR_SEARCHING_LE>", x, flags=re.S)
        lemma = text(lemma.group(1)) if lemma else head
        for block in re.findall(r"<FRASEOLOGIA\b[^>]*>(.*?)</FRASEOLOGIA>", x, flags=re.S):
            mhn = re.search(r"<FORMA_FR\b[^>]*>(.*?)</FORMA_FR>", block, flags=re.S)
            if mhn:
                for lang, tr in re.findall(r'<FORMA_TR\b[^>]*LANG_ID="(\d+)"[^>]*>(.*?)</FORMA_TR>', block, flags=re.S):
                    if lang in PIVOT and text(tr):
                        yield ["mhn", text(mhn.group(1)), PIVOT[lang], text(tr), "", "0", head]
        x = re.sub(r"<FRASEOLOGI[AE]\b.*?</FRASEOLOGI[AE]>", "", x, flags=re.S)
        for sense in re.findall(r"<SENSO\b[^>]*>(.*?)</SENSO>", x, flags=re.S):
            for lang, d in re.findall(r'<DESCRIZIONE_SE\b[^>]*LANG_ID="(\d+)"[^>]*>(.*?)</DESCRIZIONE_SE>', sense, flags=re.S):
                d = text(d)
                if lang in PIVOT and d and not re.search(r"[()\[\]=]|\bv\.", d):
                    yield ["mhn", lemma, PIVOT[lang], d, "", "0", head]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
