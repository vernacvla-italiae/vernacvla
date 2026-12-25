"""Venetian words with their Italian or English equivalent from vec.wiktionary, the Venetian-language Wiktionary,
which wiktextract (kaikki.org) does not extract and which the wiktionary-* folders therefore do not contain.

    python fetch/vecwiktionary.py <data> [--download]

--download fetches the dump vecwiktionary-latest-pages-articles.xml.bz2 (about 1.4 MB) into raw/. Three kinds of
pairs, group = kind:headword:
  (i)   trad: the Venetian entries ({{-vec-}}) with the Italian and English rows of their translation tables
        ("magnar" / "cibo", "sbrego" / "strappo"), at most 3 per pivot a headword;
  (ii)  it: the Italian entries ({{-it-}}), whose senses are defined by the Venetian word ("stoffa": "# [[stòfa]]");
  (iii) en: the English entries ({{-en-}}), defined the same way ("tobacco": "# [[tabaco]]").
In (ii) and (iii) a sense is taken only when, without the label in parentheses and the templates, it is made of
1 to 3 links and nothing else, so that definitions in prose are left out. Single words and a few locutions;
lang vec (the entries do not say which Venetian), clean=0.
"""
import bz2, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://dumps.wikimedia.org/vecwiktionary/latest/vecwiktionary-latest-pages-articles.xml.bz2"
NOT_LANG = {"ref", "rel", "syn", "ant", "der", "var", "sin", "alt", "prov"}
LANG_HDR = re.compile(r"^\{\{-([a-z]{2,3})-\}\}\s*$", re.M)
TRAD = re.compile(r"\{\{t\|(it|en)\|([^|}]+)")
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
LINKS_ONLY = re.compile(r"^\[\[[^\]]+\]\](?:\s*(?:,|;|o)\s*\[\[[^\]]+\]\])*$")


def sections(text):
    """{lang: body} of a page, split at the language headers {{-xx-}}."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    heads = [m for m in LANG_HDR.finditer(text) if m.group(1) not in NOT_LANG]
    out = {}
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        out.setdefault(m.group(1), text[m.end():end])
    return out


def defined_by_links(body):
    """Venetian words of the senses made only of links."""
    for line in body.splitlines():
        if not line.startswith("#") or line.startswith(("#:", "#*")):
            continue
        d = re.sub(r"\{\{[^{}]*\}\}", " ", line.lstrip("# "))
        d = re.sub(r"\([^()]*\)", " ", d).strip(" .:")
        d = re.sub(r"'{2,}", "", d).strip()
        if not LINKS_ONLY.match(d):
            continue
        words = [(m.group(2) or m.group(1)).strip() for m in LINK.finditer(d)]
        if len(words) <= 3:
            yield from words


def pairs(path):
    xml = bz2.open(path, "rt", encoding="utf-8").read()
    for title, ns, text in re.findall(r"<title>(.*?)</title>.*?<ns>(\d+)</ns>.*?<text[^>]*>(.*?)</text>", xml, re.S):
        if ns != "0":
            continue
        title, sec = html.unescape(title), sections(html.unescape(text))
        if "vec" in sec:
            for piv in ("it", "en"):
                seen = []
                for p, w in TRAD.findall(sec["vec"]):
                    w = w.strip()
                    if p == piv and w and w.lower() not in seen and len(seen) < 3:
                        seen.append(w.lower())
                        yield "vec", title, piv, w, "", 0, f"trad:{title}"
        for piv in ("it", "en"):
            if piv in sec:
                seen = []
                for w in defined_by_links(sec[piv]):
                    if w.lower() not in seen and w.lower() != title.lower() and len(seen) < 3:
                        seen.append(w.lower())
                        yield "vec", w, piv, title, "", 0, f"{piv}:{title}"


def main():
    out = data_dir() / "veneto" / "vecwiktionary"
    raw = out / "raw" / "vecwiktionary-pages-articles.xml.bz2"
    if "--download" in sys.argv or not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        raw.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
    write(out, pairs(raw))


if __name__ == "__main__":
    main()
