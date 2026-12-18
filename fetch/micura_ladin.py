"""Examples and locutions of the two Italian - Ladin dictionaries of the Istitut Ladin Micurá de Rü:
Dizionario italiano - ladino Val Badia (Moling, itavalbadia.ladinternet.it) and Dizionario italiano -
ladino gardenese (Forni, forniita.ladinternet.it); research use only, permission to be requested.

    python fetch/micura_ladin.py <data> --dict valbadia|gherdeina [--download]

Both run on the same platform as DILF (fetch/dilf.py), and are read the same way: the Italian headwords
of a letter come from partSearchResults.jsp and partVerticalSliderJSON.jsp (SEARCH_ALL=yes, same
session), an entry comes as JSON from partXmlResultJSON.jsp, and in its xmlLexeme every <FRASEOLOGIA>
(Italian <FORMA_FR>) and every <LOCUZIONE> (Italian <FORMA_LO>) has one or more Ladin <FORMA_TR>.
Only entries with a phrase are listed (SEARCH_TEXT_POLY = *a*, *e*, *i*, *o*, *u*); where the server
refuses a list the prefix is split by its next letter, and an entry the server refuses (it does on a
few, e.g. "casa" of Val Badia) is written as refused and not asked again. --download is resumable:
lists/ and entries.jsonl.gz (gzipped, one member per entry) in raw/ are kept, and only what is missing
is fetched, one request a second. Pairs whose numbers differ on the two sides are left out (the site
drops some digits, "la casa è di 100 mq" / "la cësa ie de 1 mq").
"""
import gzip, html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

DICTS = {  # name: (host, folder, lang)
    "valbadia": ("itavalbadia.ladinternet.it", "micura-valbadia", "lld"),
    "gherdeina": ("forniita.ladinternet.it", "forni-gherdeina", "lld_gherd"),
}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
name = sys.argv[sys.argv.index("--dict") + 1] if "--dict" in sys.argv else "valbadia"
args = [a for a in args if a != name]
HOST, FOLDER, LANG = DICTS[name]
D = os.path.join(args[0] if args else "data", "ladino", FOLDER)
R = os.path.join(D, "raw")
ENTRIES = os.path.join(R, "entries.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
B = f"https://{HOST}/applications/dictionary/frontend/site_lsi_free/local/parts/"
VOWELS = "aeiou"
ENTRY = re.compile(r"partXmlResultJSON\.jsp\?[^']*?_VP_OBJ_ID=(\d+)&LANGUAGE_ID=1&DICT_TYPE=TYPE_1_IN"
                   r"&SYNTHETIC_HOMO=(\d+)[^']*', '((?:[^'\\]|\\.)*)'")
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


def entry_list(prefix, vowel):
    """{id: headword} of the entries starting with prefix that have a phrase containing vowel; None when the
    rest of the list is refused."""
    q = ("DICTIONARY_TYPE=TYPE_1_IN&LANG_ID=1&IS_VERB_SCHEMA=undefined&SEARCH_TEXT=" + urllib.parse.quote(prefix)
         + "*&SEARCH_TEXT_POLY=" + urllib.parse.quote(f"*{vowel}*") + "&TAB_BAR_WAS_OPEN=false&LANG_IN_ID=1")
    first = get(B + "partSearchResults.jsp?" + q)
    found = {m[1]: m[3] for m in ENTRY.finditer(first)}
    v = re.findall(r"partVerticalSliderJSON\.jsp\?_VP_V_ID=(\d+)[^']*SEARCH_TEXT=[^']*&PAGE_NUMBER=", first)
    if v and found:
        rest = get(B + f"partVerticalSliderJSON.jsp?_VP_V_ID={v[-1]}&{q}&PAGE_NUMBER=1&INDEX_START=0&SEARCH_ALL=yes")
        if not rest.lstrip().startswith("{"):
            return None, found
        found.update({m[1]: m[3] for m in ENTRY.finditer(json.loads(rest)["appendHtml"])})
    return found, found


def collect(prefix, vowel):
    """entry_list, splitting the prefix by its next letter where the list is refused (down to 3 letters)."""
    found, first = entry_list(prefix, vowel)
    if found is not None:
        return found
    if len(prefix) >= 3:
        print(f"{prefix}* {vowel}: list refused, first page only", file=sys.stderr)
        return first
    out = dict(first)
    for c in "abcdefghijklmnopqrstuvwxyzàèéìòù":
        out.update(collect(prefix + c, vowel))
    return out


def download():
    os.makedirs(os.path.join(R, "lists"), exist_ok=True)
    ids = {}
    for letter in "abcdefghijklmnopqrstuvwxyz":
        for vowel in VOWELS:
            f = os.path.join(R, "lists", f"{letter}-{vowel}.json.gz")
            if not os.path.exists(f):
                save(f, collect(letter, vowel))
            ids.update(load(f))
    print(len(ids), "entries with phrases", file=sys.stderr)
    have = {e["id"] for e in entries()}
    todo = [i for i in sorted(ids, key=int) if i not in have]
    for n, i in enumerate(todo):
        page = get(B + f"partXmlResultJSON.jsp?_VP_OBJ_ID={i}&LANGUAGE_ID=1&DICT_TYPE=TYPE_1_IN"
                       "&SYNTHETIC_HOMO=0&FROM_PREVIEW=no", post=True)
        try:
            xml = json.loads(page).get("xmlLexeme", "")
        except ValueError:
            xml = None                                       # refused by the server ("error page")
        with gzip.open(ENTRIES, "at", encoding="utf-8") as f:  # one gzip member per entry
            f.write(json.dumps({"id": i, "head": ids[i], "xml": xml}, ensure_ascii=False) + "\n")
        if n % 200 == 0:
            print(f"{n}/{len(todo)}", file=sys.stderr)


def entries():
    """The entries fetched so far (a member cut by an interruption is skipped)."""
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
    """Plain text of a piece of the entry XML: links, tags and labels out."""
    s = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", s)
    s = re.sub(r"<(USO_TR|MORFOLOGIA_TR|NOTA[A-Z_]*)\b[^>]*>.*?</\1>", " ", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = " ".join(s.split()).strip(" ,;")
    return s.replace(" ’ ", "’").replace("’ ", "’")


def pairs():
    for e in entries():
        if not e["xml"]:
            continue
        x = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", e["xml"])
        head = re.sub(r"\\(.)", r"\1", e["head"])
        for tag, form in (("FRASEOLOGIA", "FORMA_FR"), ("LOCUZIONE", "FORMA_LO")):
            for block in re.findall(rf"<{tag}\b[^>]*>(.*?)</{tag}>", x, flags=re.S):
                block = re.sub(r"<FRASEOLOGIE\b.*?</FRASEOLOGIE>", "", block, flags=re.S)
                it = re.search(rf"<{form}\b[^>]*>(.*?)</{form}>", block, flags=re.S)
                if not it:
                    continue
                it = text(it.group(1))
                for tr in re.findall(r"<FORMA_TR\b[^>]*>(.*?)</FORMA_TR>", block, flags=re.S):
                    lld = text(tr)
                    if lld and re.findall(r"\d+", lld) == re.findall(r"\d+", it):
                        yield [LANG, lld, "it", it, "", "0", head]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
