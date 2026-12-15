"""Examples of DILF, the Dizionario italiano - ladino fassano of the Istitut Cultural Ladin "majon di
fascegn" (dilf.ladintal.it, 3rd online edition 2025; research use only, permission requested).

    python fetch/dilf.py <data> [--download]

The site lists the Italian headwords of a letter with partSearchResults.jsp (first page) and
partVerticalSliderJSON.jsp (the rest, SEARCH_ALL=yes, in the same session), and gives an entry as JSON
with partXmlResultJSON.jsp, whose xmlLexeme is the XML of the entry: every <FRASEOLOGIA> ("Esempi") is an
Italian phrase (<FORMA_FR>) with one or more Fassan translations (<FORMA_TR>), and so is every
<LOCUZIONE> ("Locuzioni", <FORMA_LO>).

Only the entries with phrases are fetched: the lists are asked with SEARCH_TEXT_POLY = *a*, *e*, *i*, *o*,
*u* (phrases containing that vowel), whose union is every entry with a phrase; where the server fails on a
list (it does on some entries) the prefix is split by its next letter. --download fetches the lists
and the entries (one request a second) into raw/ (lists/ and entries.jsonl.gz, gzipped); what is there is
not fetched again.
"""
import gzip, html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "dilf")
R = os.path.join(D, "raw")
ENTRIES = os.path.join(R, "entries.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
B = "https://dilf.ladintal.it/applications/dictionary/frontend/site_lsi_free/local/parts/"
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
    rest of the list is refused (the server fails on some entries: the caller splits the prefix)."""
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
    """entry_list, splitting the prefix by its next letter where the list is refused (down to 3 letters;
    below that the first page alone is kept)."""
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
        try:
            j = json.loads(get(B + f"partXmlResultJSON.jsp?_VP_OBJ_ID={i}&LANGUAGE_ID=1&DICT_TYPE=TYPE_1_IN"
                               "&SYNTHETIC_HOMO=0&FROM_PREVIEW=no", post=True))
        except ValueError:
            print(i, "not JSON, left for the next run", file=sys.stderr)
            continue
        with gzip.open(ENTRIES, "at", encoding="utf-8") as f:  # one gzip member per entry
            f.write(json.dumps({"id": i, "head": ids[i], "xml": j.get("xmlLexeme", "")}, ensure_ascii=False) + "\n")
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
    return " ".join(s.split()).strip(" ,;")


def pairs():
    """Each Italian phrase (<FORMA_FR> of a <FRASEOLOGIA>, <FORMA_LO> of a <LOCUZIONE>) with each of its
    Fassan translations."""
    for e in entries():
        x = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", e["xml"])
        head = re.sub(r"\\(.)", r"\1", e["head"])
        for tag, form in (("FRASEOLOGIA", "FORMA_FR"), ("LOCUZIONE", "FORMA_LO")):
            for block in re.findall(rf"<{tag}\b[^>]*>(.*?)</{tag}>", x, flags=re.S):
                block = re.sub(r"<FRASEOLOGIE\b.*?</FRASEOLOGIE>", "", block, flags=re.S)  # a locution's own examples
                it = re.search(rf"<{form}\b[^>]*>(.*?)</{form}>", block, flags=re.S)
                if not it:
                    continue
                it = text(it.group(1))
                for tr in re.findall(r"<FORMA_TR\b[^>]*>(.*?)</FORMA_TR>", block, flags=re.S):
                    lld = text(tr)
                    if lld:
                        yield ["lld_fassan", lld, "it", it, "", "0", head]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
