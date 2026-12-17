"""Corsican headwords of the Corsican Wiktionary (co.wiktionary.org) with their Italian, English and French
translations, and the Italian headwords of the same Wiktionary with their Corsican glosses, from the XML dump;
CC BY-SA, the Wiktionary contributors -> corso/co-wiktionary.

    python fetch/co_wiktionary.py <data> [--download]

A Corsican entry opens with {{-co-}}, gives the headword in bold (with the southern or northern form after
"(o '''...''')", which is kept as a second Corsican form) and a {{-trans-}} table with lines
":*{{it}}: [[ridere]]"; up to 2 links of each of it, en, fr are taken ("to [[laugh]]" keeps its "to"). An
Italian entry ({{-it-}}) gives its Corsican glosses as "# [[urali]], [[orale]]": each link is paired with the
Italian headword. Words and short phrases; clean=0, group = Corsican headword (or Italian headword).
"""
import bz2, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://dumps.wikimedia.org/cowiktionary/latest/cowiktionary-latest-pages-articles.xml.bz2"
D = data_dir() / "corso" / "co-wiktionary"
RAW = D / "raw" / "cowiktionary-latest-pages-articles.xml.bz2"


def links(s):
    """The items of a translation or gloss line: the [[...]] links, with the plain words around one link kept
    ("to [[laugh]]"); items are split on commas and semicolons outside links."""
    s = re.sub(r"\{\{[^{}]*\}\}|\([^()]*\)|<[^>]+>|'''?", " ", s)
    out = []
    for part in re.split(r"[,;/](?![^\[]*\]\])", s):
        if "[[" not in part:
            continue
        t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", part)
        t = " ".join(t.split()).strip(" .:!?")
        if t and not re.search(r"[\d=#\[\]{}|]", t) and len(t.split()) <= 5:
            out.append(t)
    return out


def sections(text):
    """(language code, body) for each {{-xx-}} language section of a page."""
    parts = re.split(r"\{\{-(co|it|scn|es|fr|en|la|sc|pt|nl|mul|de|src|lnstc|[a-z]{2,3})-\}\}", text)
    langs = {"co", "it", "scn", "es", "fr", "en", "la", "sc", "pt", "nl", "mul", "de", "src"}
    out, cur = [], None
    for k in range(1, len(parts), 2):
        code, body = parts[k], parts[k + 1]
        if code in langs and (cur is None or body.lstrip().startswith("{{-") or code != cur[0]):
            cur = [code, body]
            out.append(cur)
        elif cur is not None:
            cur[1] += "{{-" + code + "-}}" + body
    return out


def rows():
    raw = bz2.open(RAW, "rt", encoding="utf-8").read()
    for title, ns, text in re.findall(r"<title>(.*?)</title>\s*<ns>(\d+)</ns>.*?<text[^>]*>(.*?)</text>", raw, re.S):
        if ns != "0":
            continue
        title, text = html.unescape(title), html.unescape(text)
        for code, body in sections(text):
            if code == "co" and "{{-trans-}}" in body:
                heads = [title]
                m = re.search(r"\(o '''\[\[([^\]|]+)\]\]'''\)", body)
                if m:
                    heads.append(m[1])
                trans = body.split("{{-trans-}}", 1)[1]
                for lang, line in re.findall(r"^:\*\{\{(it|en|fr)\}\}:(.*)$", trans, re.M):
                    for t in links(line)[:2]:
                        for h in heads:
                            yield "cos", h, lang, t, "", 0, title
            elif code == "it":
                for line in re.findall(r"^#(?![:*])(.*)$", body, re.M):
                    if "{{-lnstc-}}" in line:
                        continue
                    for t in links(line)[:3]:
                        yield "cos", t, "it", title, "", 0, title


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows())
