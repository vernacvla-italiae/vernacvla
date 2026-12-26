"""The whole online vocabulary of the Ducato di Piazza Pontida (Bergamo), both directions, in the current Bergamasque
spelling: the entries that fetch/ducato_pontida.py does not read (a letter page holds only its first 100 entries, the
others are loaded by the page's "Show more words" button) and the Italian-Bergamasque half, which it does not read at
all.

    python fetch/ducato_pontida_voci.py <data> [--download]

--download asks the site for the entries as the button does (the server action loadMoreVocabularyTerms of the letter
page, 100 entries a request, one request every 1.2 s) and stores them in raw/<direction>.jsonl.gz; a letter already
complete there is not asked again, so an interrupted run resumes.

Pairs (clean=0, group = headword):
  * Bergamasque-Italian entries ("aèss sm. abete, albero delle conifere ...; aessù abete grosso"): the headword with
    the first sense of its first gloss ("aèss" = "abete"), and the phrases after the first ";", split into Bergamasque
    and Italian as in fetch/ducato_pontida.py (a word is Italian if it occurs in the Diodati Bible or in a first gloss
    and is not a Bergamasque headword, Bergamasque if it is a headword not found in that Italian or has ö or ü; a cut
    is kept only if no other cut scores as well); phrases already in lombardo/ducato-pontida are left out.
  * Italian-Bergamasque entries ("accumulare: fà 'nsèma, (a. denari) fà di sólcc, (raccogliere) tö sö, regói"): the
    Bergamasque words before the first bracket render the headword; a bracket opens a sense, whose Bergamasque words
    follow it: a bracket with the headword abbreviated ("a. denari") is a phrase, read with the headword written out
    ("accumulare denari" = "fà di sólcc"), a bracket of one or two words is an Italian synonym ("raccogliere" =
    "tö sö"), longer brackets (explanations) are left out. Forms marked "*" (Italian words used as they are) and
    cross references ("v. ...") are left out.
"""
import collections, gzip, json, re, sys, time, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
DATA = data_dir()
D = DATA / "lombardo" / "ducato-pontida-voci"
OLD = DATA / "lombardo" / "ducato-pontida" / "pairs.tsv"
DIODATI = DATA / "lombardo" / "bonaparte-matteo" / "raw" / "ita1885_vpl.zip"
SITE = "https://www.ducatodipiazzapontida.it/en/"
PAGE = {"bg-to-it": SITE + "vocabolario-bergamasco-italiano/{}", "it-to-bg": SITE + "vocabolario-italiano-bergamasco/{}"}
ACTION = "40ac777d806175349584c3b3a4273de281b5dc9341"      # loadMoreVocabularyTerms, from the page's script
LETTERS = "a b c d e f g i l m n o p q r s t u v z".split()


def raw(direction):
    return D / "raw" / f"{direction}.jsonl.gz"


def records(direction):
    try:
        for l in gzip.open(raw(direction), "rt", encoding="utf-8"):
            yield json.loads(l)
    except (FileNotFoundError, EOFError, json.JSONDecodeError):
        pass


def ask(direction, letter, offset):
    body = json.dumps([{"direction": direction, "letter": letter, "offset": offset, "limit": 100}]).encode()
    req = urllib.request.Request(PAGE[direction].format(letter), data=body, headers={
        "User-Agent": UA, "Next-Action": ACTION, "Content-Type": "text/plain;charset=UTF-8", "Accept": "text/x-component"})
    for wait in (10, 60, 0):
        try:
            data = urllib.request.urlopen(req, timeout=120).read()
            break
        except Exception as e:
            print(direction, letter, offset, e, file=sys.stderr)
            if not wait:
                raise
            time.sleep(wait)
    # React Server Components stream: "id:json" lines, and "id:T<hex length>,<text>" chunks for long strings,
    # which the json refers to as "$id"
    chunks, i = {}, 0
    while i < len(data):
        j = data.index(b":", i)
        key = data[i:j].decode()
        if data[j + 1:j + 2] == b"T":
            k = data.index(b",", j)
            n = int(data[j + 2:k], 16)
            chunks[key] = data[k + 1:k + 1 + n].decode("utf-8")
            i = k + 1 + n
        else:
            k = data.find(b"\n", j)
            k = len(data) if k < 0 else k
            chunks[key] = json.loads(data[j + 1:k])
            i = k + 1
    res = chunks["1"]
    for t in res["terms"]:
        for f in ("italian", "bergamasco"):
            v = t[f]
            if isinstance(v, str) and re.fullmatch(r"\$[0-9a-f]+", v):
                t[f] = chunks[v[1:]]
    return res


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for direction in PAGE:
        old = list(records(direction))
        done = {r["letter"] for r in old if r.get("complete")}
        with gzip.open(raw(direction), "wt", encoding="utf-8") as f:     # rewrite without an interrupted letter
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in old if r["letter"] in done)
            for letter in LETTERS:
                if letter in done:
                    continue
                offset, more = 0, True
                while more:
                    time.sleep(1.2)
                    res = ask(direction, letter, offset)
                    for t in res["terms"]:
                        f.write(json.dumps({"letter": letter, "head": t["italian"], "body": t["bergamasco"]},
                                           ensure_ascii=False) + "\n")
                    offset += len(res["terms"])
                    more = res["hasMore"] and res["terms"]
                f.write(json.dumps({"letter": letter, "complete": True, "total": offset}) + "\n")
                f.flush()
                print(direction, letter, offset, file=sys.stderr)


if "--download" in sys.argv:
    download()

WORD = re.compile(r"[\wàèéìòóùöü]+(?:['’‘])?|['’‘][\wàèéìòóùöü]+", re.I)
POS = re.compile(r"^(?:(?:s|sm|sf|ms|smf|agg|avv|v|v\.tr|v\.intr|v\.rifl|tr|intr|rifl|pron|prep|cong|inter|interiez|"
                 r"art|num|loc|loc\.avv|pl|inv|m|f)\.\s*)+")


def words(s):
    return [w.lower().strip("'’‘") for w in WORD.findall(s)]


def clean(s):
    return " ".join(s.replace("’", "'").replace("‘", "'").replace("\xa0", " ").split()).strip(" ,.;:")


bg = [r for r in records("bg-to-it") if "head" in r]
ib = [r for r in records("it-to-bg") if "head" in r]

# --- the Italian and Bergamasque word lists of fetch/ducato_pontida.py, from the whole vocabulary
ITA = collections.Counter()
for line in zipfile.ZipFile(DIODATI).read("ita1885_vpl.txt").decode("utf-8-sig").splitlines():
    ITA.update(words(line[line.find(" ", 4):]))
for r in bg:
    ITA.update(words(POS.sub("", r["body"].split(";")[0])))
ITA.update(w for r in ib for w in words(r["head"]))
BGW = {w for r in bg for w in words(re.sub(r"\(.*?\)", "", r["head"]))}
ITO = {w for w in ITA if w not in BGW}


def side(w):
    """+1 Bergamasque-only, -1 Italian-only, 0 either or unknown."""
    if re.search(r"[öü]", w) or (w in BGW and w not in ITA):
        return 1
    return -1 if w in ITO else 0


def split(seg):
    toks = seg.split()
    cuts = []
    for k in range(2, len(toks)):
        lw = [side(w) for t in toks[:k] for w in words(t)]
        rw = [side(w) for t in toks[k:] for w in words(t)]
        if -1 in lw or 1 in rw or 1 not in lw or -1 not in rw:
            continue
        cuts.append((sum(x == 1 for x in lw) + sum(x == -1 for x in rw), k))
    if not cuts:
        return None
    cuts.sort(reverse=True)
    if len(cuts) > 1 and cuts[1][0] == cuts[0][0]:
        return None
    k = cuts[0][1]
    return " ".join(toks[:k]), " ".join(toks[k:])


BADCUT = re.compile(r"\s(?:de|di)$")
BADCUT_IT = re.compile(r"(?:ai|coi|mai) ")
EXPLAIN = re.compile(r"(?:modo ironico|modo di dire|quella in cui|quello in cui|si dice|detto di|scherzosamente|"
                     r"per indicare|parlando)\b")
WHOLE = {"paese che vai"}

old = set()
for l in open(OLD, encoding="utf-8"):
    c = l.rstrip("\n").split("\t")
    old.add((c[1], c[3]))

rows = []
for r in bg:
    head, body = clean(r["head"]), r["body"].replace("’", "'").replace("‘", "'").replace("\xa0", " ")
    body = re.sub(r"^((?:\S+\.\s*)+)e (?=(?:s|sm|sf|agg|avv|v)\.)", r"\1", body)    # "agg. e sm. benestante"
    if not body.strip() or "(v." in head or re.search(r"\b(?:s|sm|sf|agg|avv|v)\.", head):
        continue
    hw = re.split(r",|\(", head)[0].strip()
    group = hw
    # the headword and the first sense of its first gloss
    first = POS.sub("", re.sub(r"^(?:[a-z.]+\s+)*?e (?=(?:s|sm|sf|ms|agg|avv)\.)", "", POS.sub("", body.split(";")[0].strip())))
    if not re.match(r"[(\[]", first) and not body.startswith("loc."):
        gloss = clean(re.split(r",|\(|\[", first)[0])
        if gloss and len(gloss.split()) <= 4 and not re.search(r"[öü]|\d", gloss) and hw and " " not in hw.strip():
            rows.append(("lmo_east", hw, "it", gloss, "", 0, group))
    # the phrases after the first ";"
    for seg in body.split(";")[1:]:
        seg = re.sub(r"^\s*(?:\((?:prov|fig|scherz|iron|spreg|euf|pop)\.\)|modo di dire:|prov\.)\s*", "", seg.strip())
        if not seg or re.match(r"\((?:dim|f|accr|pegg|rifl|pl|vezz)\.", seg) or re.search(r"\(v\.|\bv\. ", seg):
            continue
        seg = re.sub(r"\s*\([^)]*\)", "", seg)
        if re.search(r"[()\[\]]", seg):
            continue
        s = split(seg)
        if not s:
            continue
        b, it = s
        if "," not in b and it.split(",")[0] not in WHOLE:
            it = it.split(",")[0]
        it, b = it.strip(" .:"), b.strip(" ,.:")
        if BADCUT.search(b) or BADCUT_IT.match(it) or EXPLAIN.match(it) or re.search(r"[öü]|gh'a", it):
            continue
        if "," in b or re.search(r"[()\[\]]", b + it):
            continue                                       # a list of forms with an explanation, or a stray bracket
        if len(b.split()) >= 2 and (" ".join(b.split()), " ".join(it.split())) not in old:
            rows.append(("lmo_east", b, "it", it, "", 0, group))

# --- Italian-Bergamasque entries: "accumulare" -> "fà 'nsèma, (a. denari) fà di sólcc, (raccogliere) tö sö, regói"
n_ib = 0
for r in ib:
    head, body = clean(r["head"]), r["body"].replace("’", "'").replace("‘", "'").replace("\xa0", " ")
    if not body.strip() or "(v." in body[:4] or re.search(r"\s", head.strip()) and "(" in head:
        continue
    head = re.sub(r"\s*\(.*?\)", "", head).strip()
    abbr = head[0].lower() + "."
    sense = head
    for part in re.split(r"(\([^()]*\))", body):
        if part.startswith("("):
            inner = part[1:-1].strip()
            sides = [side(w) for w in words(inner)]
            if 1 in sides or not sides or re.search(r"[öü]", inner) or not any(w in ITA for w in words(inner)):
                continue                       # Bergamasque variants in brackets ("fà ègn ol süspìs (ol satù)")
            if re.search(r"(?<![\w])" + re.escape(abbr), inner.lower()) and len(inner.split()) <= 6:
                sense = re.sub(r"(?<![\w])" + re.escape(abbr), head, inner, flags=re.I)
            elif len(inner.split()) <= 2 and not re.search(r"[.=]|\bv\b|fig|scherz|dial|ant|pop", inner):
                sense = inner
            else:
                sense = None
            continue
        if sense is None:
            continue
        for form in part.split(","):
            form = clean(form)
            if not form or "*" in form or re.match(r"v\.", form) or re.search(r"[\[\]()=]|\d", form):
                continue
            if form.lower() == sense.lower() or re.match(r"(?:del|de|di|dal|che|e|o)\s", form):
                continue                       # the tail of a phrase cut by a comma ("barél del vì, del öle")
            if False:
                continue
            rows.append(("lmo_east", form, "it", clean(sense.split(",")[0]), "", 0, head))
            n_ib += 1
rows = [r for r in rows if not any(side(w) == 1 for w in words(r[3])) and not re.match(r"a ergü\b", r[1])
        and not re.match(r"di ", r[3])]   # Bergamasque left on the Italian side
print(len(bg), "Bergamasque-Italian and", len(ib), "Italian-Bergamasque entries,", n_ib, "rows from the latter",
      file=sys.stderr)
print(write(D, rows), file=sys.stderr)
