"""Piedmontese headwords of the Piedmontese Wiktionary in the Wikimedia Incubator (Wt/pms), each with the
Italian and English words of its "An d'àutre lenghe" line (CC BY-SA 4.0).

    python fetch/wiktionary_incubator_pms.py <data> [--download]

Each sense of an entry may end with a line such as
"#* '''An d'àutre lenghe''': anglèis: ''fish''; fransèis: ''poisson''; italian: ''pesce''; ...";
every Italian (italian) and English (anglèis) word of it is paired with the headword of the page
("Piemontèis: '''pess'''"). The pages of Italian words explained in Piedmontese (Wt/pms/Italian/...)
are left out, and so are items with a note or a slash. English verbs keep their "to".
"""
import gzip, json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "wiktionary-incubator")
RAW = os.path.join(D, "raw", "wt_pms.json.gz")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    pages, cont = {}, {}
    while True:
        q = {"action": "query", "generator": "allpages", "gapprefix": "Wt/pms/", "gaplimit": "50",
             "prop": "revisions", "rvprop": "content", "rvslots": "main", "format": "json", "formatversion": "2"}
        q.update(cont)
        url = "https://incubator.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA})))
        for p in d.get("query", {}).get("pages", []):
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        time.sleep(1)
        if "continue" not in d:
            break
        cont = d["continue"]
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)

pages = json.load(gzip.open(RAW, "rt", encoding="utf-8"))
HEAD = re.compile(r"Piemontèis\W*:?\s*'''([^']+)'''")
LANG = re.compile(r"(italian|anglèis)\s*:\s*([^;]+)", re.I)
rows, seen = [], set()
for title in sorted(pages):
    text = pages[title]
    if title.startswith("Wt/pms/Italian/") or text.startswith("#REDIRECT"):
        continue
    m = HEAD.search(text)
    if not m:
        continue
    head = m.group(1).strip()
    if not re.fullmatch(r"[\w'’ -]+", head):
        continue
    for line in text.splitlines():
        if "lenghe" not in line:
            continue
        line = line.split("lenghe", 1)[1]
        for lang, items in LANG.findall(line):
            pivot = "it" if lang.lower() == "italian" else "en"
            for item in re.split(r",|/", items):
                item = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", item)
                item = " ".join(item.replace("''", "").split()).strip(" .")
                if not item or not re.fullmatch(r"[\w'’ -]+", item) or len(item.split()) > 4 \
                        or item.lower() == head.lower():   # spelled as its gloss: teaches nothing
                    continue
                key = (head, pivot, item)
                if key not in seen:
                    seen.add(key)
                    rows.append(["pms", head, pivot, item, "", "0", head])

with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
