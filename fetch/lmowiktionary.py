"""Lombard words with their Italian or English equivalent from lmo.wiktionary, the Lombard-language Wiktionary
(about 36,000 entries, mostly Milanese in the Noeuva Ortografia Lombarda or in classical Milanese spelling), which
wiktextract (kaikki.org) does not extract and which the wiktionary-* folders therefore do not contain.

    python fetch/lmowiktionary.py <data> [--download]

--download fetches the dump lmowiktionary-latest-pages-articles.xml.bz2 (about 5 MB) into raw/. Four kinds of
pairs, group = kind:headword:
  (i)   trad: the Lombard entries ({{-lmo-}}) with the Italian and English rows of their translation tables
        ("*{{italian}}: (1) [[merdaio]] "m"; (2) [[impresa]] di [[spurgo]]"), at most 3 per pivot a headword;
  (ii)  it: the Italian entries ({{-it-}}), whose senses are defined by the Lombard word ("pesce": "# [[pess]]");
  (iii) en: the English entries ({{-en-}}), defined the same way;
  (iv)  ex: the usage examples of the English entries translated into Lombard ("#: English = Lombard").
In (ii) and (iii) a sense is taken only when, without the label in parentheses and the templates, it is made of
1 to 3 links and nothing else, so that definitions in prose are left out. Redirect entries (spelling variants) are
skipped. Single words and locutions, lang lmo (the entries are western Lombard, mostly Milanese), clean=0.
"""
import bz2, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://dumps.wikimedia.org/lmowiktionary/latest/lmowiktionary-latest-pages-articles.xml.bz2"
LANG_HDR = re.compile(r"^==\s*\{\{-([a-z]{2,3})-\}\}\s*==\s*$", re.M)
TRAD = re.compile(r"^\*\s*\{\{(italian|ingles)\}\}\s*:(.*)$", re.M)
PIVOT = {"italian": "it", "ingles": "en"}
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
LINKS_ONLY = re.compile(r"^\[\[[^\]]+\]\](?:\s*(?:,|;|o|e)\s*\[\[[^\]]+\]\])*$")
PLAIN = re.compile(r"^[^\W\d_][\w'’ -]*[^\W\d_]$")


def sections(text):
    """{lang: body} of a page, split at the language headers == {{-xx-}} ==."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    heads = list(LANG_HDR.finditer(text))
    out = {}
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.setdefault(m.group(1), text[m.end():end])
    return out


def unlink(s):
    return LINK.sub(lambda m: (m.group(2) or m.group(1)), s)


def trad_items(row):
    """Equivalents of a translation row: senses split at ";", synonyms at "," or "/", without the sense
    numbers, the gender marks ("m", ''f'') and the templates."""
    row = re.sub(r"\{\{[^{}]*\}\}", " ", row)
    for item in re.split(r"[;,/]", row):
        item = re.sub(r"\(\s*[\d\w–-]{1,6}\s*\)", " ", item)            # (1), (1a), (1–2)
        item = re.sub(r"[\"']+\s*[mf](?:\s*pl)?\.?\s*[\"']+", " ", item)   # "m", ''f''
        item = " ".join(unlink(item).replace("'''", "").split()).strip(" .:")
        if item and PLAIN.match(item) and len(item.split()) <= 5:
            yield item


def defined_by_links(body):
    """Lombard words of the senses made only of links."""
    for line in body.splitlines():
        if not line.startswith("#") or line.startswith(("#:", "#*")):
            continue
        d = re.sub(r"\{\{[^{}]*\}\}", " ", line.lstrip("# "))
        d = re.sub(r"''\([^()]*\)''|\([^()]*\)", " ", d).strip(" .:")
        d = re.sub(r"'{2,}", "", d).strip()
        if not LINKS_ONLY.match(d):
            continue
        words = [(m.group(2) or m.group(1)).strip() for m in LINK.finditer(d)]
        if len(words) <= 3:
            yield from (w for w in words if PLAIN.match(w))


def examples(body):
    """English usage examples with their Lombard translation, "#: English = Lombard"."""
    for line in body.splitlines():
        if not line.startswith("#:") or line.count(" = ") != 1:
            continue
        en, lmo = line[2:].split(" = ")
        en, lmo = (re.sub(r"\(\[http[^)]*\)|\[http\S+ [^\]]*\]|\{\{[^{}]*\}\}|<[^>]+>", " ", s) for s in (en, lmo))
        en, lmo = (" ".join(unlink(s).replace("'''", "").replace("''", "").split()).strip(' "“”') for s in (en, lmo))
        if lmo and en and "..." not in lmo and "…" not in lmo and "[" not in lmo + en:
            yield lmo, en


def pairs(path):
    xml = bz2.open(path, "rt", encoding="utf-8").read()
    for title, ns, text in re.findall(r"<title>(.*?)</title>.*?<ns>(\d+)</ns>.*?<text[^>]*>(.*?)</text>", xml, re.S):
        if ns != "0":
            continue
        title, sec = html.unescape(title), sections(html.unescape(text))
        body = sec.get("lmo", "")
        if body and "{{redirezzion" not in body and PLAIN.match(title):
            for piv in ("it", "en"):
                seen = []
                for name, row in TRAD.findall(body):
                    if PIVOT[name] != piv:
                        continue
                    for w in trad_items(row):
                        if w.lower() not in seen and len(seen) < 3:
                            seen.append(w.lower())
                            yield "lmo", title, piv, w, "", 0, f"trad:{title}"
        for piv in ("it", "en"):
            if piv in sec:
                seen = []
                for w in defined_by_links(sec[piv]):
                    if w.lower() not in seen and w.lower() != title.lower() and len(seen) < 3:
                        seen.append(w.lower())
                        yield "lmo", w, piv, title, "", 0, f"{piv}:{title}"
        if "en" in sec:
            for lmo, en in examples(sec["en"]):
                yield "lmo", lmo, "en", en, "", 0, f"ex:{title}"


def main():
    out = data_dir() / "lombardo" / "lmowiktionary"
    raw = out / "raw" / "lmowiktionary-latest-pages-articles.xml.bz2"
    if "--download" in sys.argv or not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        raw.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
    write(out, pairs(raw))


if __name__ == "__main__":
    main()
