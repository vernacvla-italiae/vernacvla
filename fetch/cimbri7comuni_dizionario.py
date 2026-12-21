"""Examples and locutions of the online dictionary of the Cimbrian of the Sette Comuni (Bóartpuuch dar
zimbrischen zungen von Siban Komäun, ed. Luca Panieri with Elisa Cugliana and Carlo Zoli, Istituto di Cultura
Cimbra, Roana; dizionario.cimbri7comuni.it; research use only, permission to be requested).

    python fetch/cimbri7comuni_dizionario.py <data> [--download]

The site runs the same dictionary software as DILF (fetch/dilf.py): partSearchResults.jsp gives the first page
of the Cimbrian headwords starting with a letter and partVerticalSliderJSON.jsp (SEARCH_ALL=yes, same session)
the rest; partXmlResultJSON.jsp gives an entry as JSON, whose xmlLexeme is the XML of the entry. Unlike DILF,
the entries are Cimbrian: every <FRASEOLOGIA> is a Cimbrian phrase (<FORMA_FR>, in the dictionary's
standard spelling; <FORMA_FR_ORIGINALE> is the spelling of the source it is quoted from) with one or more
Italian translations (<FORMA_TR>), and so is every <LOCUZIONE> (<FORMA_LO>). The phrase filter of the search
does not select the entries with phrases here, so every entry is fetched. --download fetches the lists and
the entries (one request a second) into raw/ (lists/ and entries.jsonl.gz, gzipped); what is there is not
fetched again, so an interrupted run is resumed by running it again.

Most phrases are of the Sette Comuni; those that <LINGUA_FR> marks as XIII Comuni or Luserna are filed as cim
too (as in cimbro/wiktionary-esempi), with the variety in the group: group = variety:headword. The editors'
normalised forms "(= ...)" are removed and phrases with an unread word "[?]" are left out. clean=0.
"""
import gzip, html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "dizionario-sette-comuni")
R = os.path.join(D, "raw")
ENTRIES = os.path.join(R, "entries.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://dizionario.cimbri7comuni.it/"
B = SITE + "applications/dictionary/frontend/site_lsi_free/local/parts/"
LETTERS = "abcdefghijklmnopqrstuvwxyzäöü"
ENTRY = re.compile(r"partXmlResultJSON\.jsp\?[^']*?_VP_OBJ_ID=(\d+)&[^']*?LANGUAGE_ID=6&DICT_TYPE=TYPE_1_IN"
                   r"&SYNTHETIC_HOMO=(\d+)[^']*', '((?:[^'\\]|\\.)*)'")
VARIETY = {"Sette": "7c", "XIII": "13c", "Luserna": "lusern"}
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


def entry_list(letter):
    """{id: headword} of the Cimbrian entries starting with letter."""
    q = ("DICTIONARY_TYPE=TYPE_1_IN&LANG_ID=6&IS_VERB_SCHEMA=undefined&SEARCH_TEXT=" + urllib.parse.quote(letter)
         + "*&TAB_BAR_WAS_OPEN=false&LANG_IN_ID=6")
    first = get(B + "partSearchResults.jsp?" + q)
    found = {m[1]: m[3] for m in ENTRY.finditer(first)}
    v = re.findall(r"partVerticalSliderJSON\.jsp\?_VP_V_ID=(\d+)[^']*SEARCH_TEXT=[^']*&PAGE_NUMBER=", first)
    if v:
        rest = get(B + f"partVerticalSliderJSON.jsp?_VP_V_ID={v[-1]}&{q}&PAGE_NUMBER=1&INDEX_START=0&SEARCH_ALL=yes")
        if rest.lstrip().startswith("{"):
            found.update({m[1]: m[3] for m in ENTRY.finditer(json.loads(rest)["appendHtml"])})
        else:
            print(f"{letter}*: rest of the list refused, first page only", file=sys.stderr)
    return found


def download():
    os.makedirs(os.path.join(R, "lists"), exist_ok=True)
    get(SITE)  # session cookie
    ids = {}
    for letter in LETTERS:
        f = os.path.join(R, "lists", f"{letter}.json.gz")
        if not os.path.exists(f):
            save(f, entry_list(letter))
        ids.update(load(f))
    print(len(ids), "entries", file=sys.stderr)
    have = {e["id"] for e in entries()}
    todo = [i for i in sorted(ids, key=int) if i not in have]
    for n, i in enumerate(todo):
        try:
            j = json.loads(get(B + f"partXmlResultJSON.jsp?_VP_OBJ_ID={i}&LANGUAGE_ID=6&DICT_TYPE=TYPE_1_IN"
                               "&SYNTHETIC_HOMO=0&FROM_PREVIEW=no", post=True))
        except ValueError:
            print(i, "not JSON, left for the next run", file=sys.stderr)
            continue
        x = j.get("xmlLexeme", "")
        x = re.sub(r"<img\b[^>]*>(?:</img>)?", "", x)  # sound buttons: most of the size
        with gzip.open(ENTRIES, "at", encoding="utf-8") as f:  # one gzip member per entry
            f.write(json.dumps({"id": i, "head": ids[i], "xml": x}, ensure_ascii=False) + "\n")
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
    s = re.sub(r"<(NOTA[A-Z_]*|NOTE_[A-Z]+|USO_TR|MORFOLOGIA_TR)\b[^>]*>.*?</\1>", " ", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return " ".join(s.split()).strip(" ,;")


def pairs():
    """Each Cimbrian phrase (<FORMA_FR> of a <FRASEOLOGIA>, <FORMA_LO> of a <LOCUZIONE>) with each of its
    Italian translations."""
    for e in entries():
        x = re.sub(r'<a\s[^>]*?href="[^"]*"[^>]*>|</a>', "", e["xml"])
        head = text(re.sub(r"\\(.)", r"\1", e["head"]))
        for tag, form in (("FRASEOLOGIA", "FORMA_FR"), ("LOCUZIONE", "FORMA_LO")):
            for block in re.findall(rf"<{tag}\b[^>]*>(.*?)</{tag}>", x, flags=re.S):
                block = re.sub(r"<FRASEOLOGIE\b.*?</FRASEOLOGIE>", "", block, flags=re.S)  # a locution's own examples
                cim = re.search(rf"<{form}\b[^>]*>(.*?)</{form}>", block, flags=re.S)
                if not cim:
                    continue
                cim = text(cim.group(1))
                lang = re.search(r"<LINGUA_FR\b[^>]*>(.*?)</LINGUA_FR>", block, flags=re.S)
                var = next((v for k, v in VARIETY.items() if lang and k in lang.group(1)), "7c")
                cim = re.sub(r"\s*\(=[^)]*\)", "", cim)  # the editors' normalised form of a word, "(= rìchtansich au)"
                cim = re.sub(r"\s*\((?:[a-zà-ù]+\.\s*/?\s*)+\)", "", cim)  # grammar labels, "(avv./prep.)"
                for it in re.findall(r"<FORMA_TR\b[^>]*>(.*?)</FORMA_TR>", block, flags=re.S):
                    it = re.sub(r"\s*\(=[^)]*\)", "", text(it))
                    if it and cim and "[?]" not in cim + it:  # a word the editors could not read or translate
                        yield ["cim", cim, "it", it, "", "0", f"{var}:{head}"]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
