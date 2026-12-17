"""Example sentences, phrases and word lists of the Wikibooks courses of Lombard and Piedmontese
(it.wikibooks "Lombardo", "Insubre", "Piemontese"; en.wikibooks "Lombard", "Insubric") and of the
Piedmontese phrasebook of en.wikivoyage; CC BY-SA 4.0, the contributors of Wikibooks and Wikivoyage.

    python fetch/wikibooks_nw.py <data> [--download]

Four patterns give pairs: (i) a grammar example followed by "(tradotto in italiano: ...)", "(traduzione
in italiano: ...)", "(in italiano: ...)", "(translated into English: ...)" or "(in English: ...)", the
example being the text before the parenthesis or the line above it; (ii) the Piedmontese idioms and
proverbs in bold italics followed by "letteralm." and the literal translation, which is the one taken;
(iii) the bullet lists "*Italian = ''dialect''" or "*''dialect'' = Italian" (one side in italics);
(iv) the phrasebook lines "; English : Piedmontese (''pronunciation'')". Markup, colour spans, labels
("Affermativa:"), grammaticality marks ("(SI)"), notes in parentheses and alternatives after "/" are
dropped, and so are the idioms that end in a dangling preposition or conjunction ("esse bon a"). Lombard books (mostly
Milanese, in the New Lombard Orthography or in the classical Milanese spelling): lmo; Piedmontese: pms.
clean=0, group = site/book page. --download fetches the wikitext of every page into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BOOKS = (("it.wikibooks", "Lombardo"), ("it.wikibooks", "Piemontese"), ("it.wikibooks", "Insubre"),
         ("en.wikibooks", "Lombard"), ("en.wikibooks", "Insubric"), ("en.wikibooks", "Piedmontese"),
         ("en.wikibooks", "Ligurian"), ("it.wikibooks", "Ligure"), ("it.wikibooks", "Genovese"),
         ("en.wikivoyage", "Piedmontese phrasebook"), ("en.wikivoyage", "Ligurian phrasebook"),
         ("en.wikivoyage", "Lombard phrasebook"))
D = data_dir() / "comuni" / "wikibooks-nw"
RAW = D / "raw" / "pages.json.gz"
Q5 = "'" * 5


def download():
    pages = {}
    for site, prefix in BOOKS:
        q = dict(action="query", generator="allpages", gapprefix=prefix, gaplimit=200, prop="revisions",
                 rvprop="content", rvslots="main", format="json", formatversion=2)
        cont = {}
        while True:
            time.sleep(1)
            url = f"https://{site}.org/w/api.php?" + urllib.parse.urlencode({**q, **cont})
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
            for p in d.get("query", {}).get("pages", []):
                if "revisions" in p and (p["title"] == prefix or p["title"].startswith(prefix + "/")):
                    pages[f"{site}|{p['title']}"] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            cont = d["continue"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)


def strip(t):
    t = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^/]*/>", "", t)
    t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"\[\[(?:[^]|]*\|)?([^]]*)\]\]", r"\1", t)
    t = re.sub(r"<[^>]+>|'{2,}|\[\w+:[^]]*\]", "", t)
    return re.sub(r"\s+", " ", t.replace("&nbsp;", " ")).strip()


def first(t):
    """The first alternative: no notes in parentheses, nothing after "/", ";" or "oppure"."""
    t = re.sub(r"\([^)]*\)|\[[^]]*\]|\\[^\\]*\\", "", t)
    t = re.split(r"\s/\s|/(?=\s*\w)|;|\boppure\b|\banche\b", t)[0]
    return t.strip(" ,.:-=…")


MARK = re.compile(r"\((?:tradotto in (?:\[\[)?italiano(?:\]\])?|traduzione in italiano|in italiano|translated into "
                  r"(?:\[\[)?english(?:\]\])?|in english)\s*:\s*", re.I)
LABEL = re.compile(r"^(?:\(\w\)|\d+\.|Affermativa:|Negativa:|Interrogativa:|Esempi?o?:|Examples?:|Affirmative:|"
                   r"Negative:|Interrogative:)\s*", re.I)
NOISE = re.compile(r"(?i)\b(?:tradott|traduz|translat|esempi|example|dialett|dialect|soggetto|subject|pronom|"
                   r"verbo|verb|particell|particle)\w*")
DANGLE_D = re.compile(r"(?:\s|')(?:'d|ëd|d|a|che|un|ant)$")
DANGLE_I = re.compile(r"\s(?:di|a|che|uno|il|in|da|del)$")


def dialect(t):
    t = LABEL.sub("", strip(t).lstrip(":*#; "))
    t = LABEL.sub("", t)
    t = t.split("→")[-1].replace("...", " ").replace("…", " ")
    t = re.sub(r"\s*\((?:SI|\s*)\)", "", t)          # grammaticality mark, emptied template
    t = re.sub(r"\s+", " ", t).strip(" :")
    if not t or ":" in t or "=" in t or "+" in t or NOISE.search(t):
        return ""
    return t


def main():
    if "--download" in sys.argv or not RAW.exists():
        download()
    rows = []
    pages = json.load(gzip.open(RAW, "rt", encoding="utf-8"))
    for key, text in pages.items():
        site, title = key.split("|", 1)
        lang = "pms" if title.startswith(("Piemontese", "Piedmontese")) else "lmo"
        group = f"{site}/{title}"
        prev = ""
        for line in re.sub(r"<br\s*/?>|</br>", "\n", text).split("\n"):
            m = MARK.search(line)
            if m:                                   # (i) example with its translation
                piv = "en" if "ngl" in m.group(0).lower() else "it"
                rest = line[m.end():]
                ref = strip(rest[:rest.rfind(")")] if ")" in rest else rest)
                ref = re.split(r"\s/\s?|/(?=[A-Z])", ref)[0].strip()
                d = dialect(line[:m.start()]) or dialect(prev)
                if d and ref:
                    rows.append((lang, d, piv, ref, "", 0, group))
                prev = ""
                continue
            if strip(line):
                prev = line
            m = re.match(r"\s*" + Q5 + r"(.+?)" + Q5 + r"\s*[:.]?\s*letteralm\.?\s*'{2,5}(.+?)'{2,5}", line, re.I)
            if m:                                   # (ii) Piedmontese idioms, literal translation
                d, ref = first(strip(m.group(1))), first(strip(m.group(2)))
                if not (DANGLE_D.search(d) or DANGLE_I.search(ref)):    # not a fragment ("esse bon a")
                    rows.append((lang, d, "it", ref, "", 0, group))
                continue
            m = re.match(r"\s*\*+\s*(.+?)\s+=\s+(.+)$", line)
            if m:                                   # (iii) bullet lists, one side in italics
                a, b = m.group(1).strip(), m.group(2).strip()
                if a.startswith("''") and not b.startswith("''"):
                    d, ref = a, b
                elif b.startswith("''") and not a.startswith("''"):
                    d, ref = b, a
                else:
                    continue
                d = re.match(r"''(.+?)''", d)
                if d:                               # the en.wikibooks lists gloss in English
                    piv = "en" if site.startswith("en.") else "it"
                    rows.append((lang, first(strip(d.group(1))), piv, first(strip(ref)), "", 0, group))
                continue
            m = re.match(r";\s*(.+?)\s+:\s+(.+?)\s*\(''.*''\)\s*$", line)
            if m and site.endswith("wikivoyage"):   # (iv) phrasebook
                en, d = first(strip(m.group(1))), first(strip(m.group(2)))
                if re.search(r"[^\W\d_]{2}", d):
                    rows.append((lang, d, "en", en, "", 0, group))
    D.mkdir(parents=True, exist_ok=True)
    print(sum(write(D, rows).values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()
