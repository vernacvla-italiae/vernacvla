"""Al dialàtt bulgnaiṡ (www.bulgnais.com), the site on the Bolognese dialect of Daniele Vitali, Luigi Lepri and their
co-authors, which writes each paragraph in Bolognese (red) followed by a dash and its Italian (teal): "Int la Raid:
bâsta andèr al indirézz - In rete: basta andare all'indirizzo". -> emiliano/bulgnais.

    python fetch/bulgnais.py [<data>] [--download]

--download walks the pages of the site (the .html links of each page under www.bulgnais.com, without the
ventoesole/ versions, see vento_sole.py) at one request a second, keeping each page gzipped in raw/; it is
resumable. In each block of the page (paragraph, cell, list item) the text in red (#FF0000) is Bolognese and the
text in teal (#008080) Italian; a block gives a pair when it has both, the Bolognese all before the Italian, and the
dash between them. The Bolognese side keeps the uncoloured words between its red runs (names, addresses), the
Italian side the uncoloured words between its teal runs. Blocks are cut into sentences and aligned with _align.py
when both sides have more than one sentence. The texts are site prose (news, presentations, the course, the
pages on cooking, history and the Bolognese puppets), in the spelling of Vitali and Lepri; clean=0, group = page.
"""
import gzip, html, re, sys, time, pathlib, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.bulgnais.com/"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "bulgnais"
RAW = D / "raw"
BOL, ITA = "#ff0000", "#008080"
BLOCK = {"p", "td", "li", "div", "h1", "h2", "h3", "h4", "tr", "table", "body", "blockquote"}


def fname(path):
    return RAW / ((path.replace("/", "__") or "index.html") + ".gz")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    todo, seen = ["", "mappasito.html"], set()
    while todo:
        path = todo.pop(0)
        if path in seen:
            continue
        seen.add(path)
        f = fname(path)
        if f.exists():
            b = gzip.decompress(f.read_bytes())
        else:
            time.sleep(1.05)
            try:
                b = urllib.request.urlopen(urllib.request.Request(SITE + path, headers=UA), timeout=120).read()
            except urllib.error.HTTPError:
                b = b""
            f.write_bytes(gzip.compress(b))
            print(path or "/", flush=True)
        for href in re.findall(r'(?i)href="([^"#?]+\.html?)"', b.decode("cp1252", "replace")):
            u = urllib.parse.urljoin(SITE + path, href.strip())
            if u.startswith(SITE) and "/ventoesole/" not in u:
                p = u[len(SITE):]
                if p not in seen and p not in todo:
                    todo.append(p)


class Blocks(HTMLParser):
    """Blocks of a page as lists of (colour, text) runs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.blocks, self.cur, self.skip = [], [], [], 0

    def flush(self):
        if any(t.strip() for _, t in self.cur):
            self.blocks.append(self.cur)
        self.cur = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        if tag in BLOCK:
            self.flush()
        if tag == "br":
            self.cur.append((None, " "))
        if tag in ("font", "span"):
            c = (a.get("color") or "").lower()
            m = re.search(r"color:\s*(#[0-9a-fA-F]{6})", a.get("style") or "")
            self.stack.append((tag, c or (m[1].lower() if m else None)))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag in BLOCK:
            self.flush()
        if tag in ("font", "span"):
            for k in range(len(self.stack) - 1, -1, -1):
                if self.stack[k][0] == tag:
                    del self.stack[k]
                    break

    def handle_data(self, data):
        if not self.skip:
            colour = next((c for _, c in reversed(self.stack) if c), None)
            self.cur.append((colour, data))


def clean(s):
    s = " ".join(s.replace("\xa0", " ").split())
    return s.strip(" -–").strip()


def pairs(runs):
    """(Bolognese, Italian) of a block, or None. The runs are joined without spaces: the site often sets a letter
    such as ṡ in a run of its own inside a word ("bulgnai" + "ṡ")."""
    kinds = [("b" if c == BOL else "i" if c == ITA else "o") if t.strip() else "w" for c, t in runs]
    texts = [t for _, t in runs]
    if "b" not in kinds or "i" not in kinds:
        return None
    lb = max(k for k, x in enumerate(kinds) if x == "b")
    fi = min(k for k, x in enumerate(kinds) if x == "i")
    if lb > fi:
        return None
    between = "".join(texts[lb + 1:fi])
    if not re.search(r"(^|\s)[-–](\s|$)", " " + between + " ") and not re.search(r"\s[-–]\s*$", texts[lb]):
        return None
    fb = min(k for k, x in enumerate(kinds) if x == "b")
    li = max(k for k, x in enumerate(kinds) if x == "i")
    b = clean("".join(texts[fb:lb + 1]))
    i = clean("".join(texts[fi:li + 1]))
    return (b, i) if b and i else None


def rows():
    for f in sorted(RAW.glob("*.gz")):
        page = gzip.decompress(f.read_bytes()).decode("cp1252", "replace")
        p = Blocks()
        p.feed(page)
        p.flush()
        group = f.name[:-3].replace("__", "/")
        for runs in p.blocks:
            r = pairs(runs)
            if not r:
                continue
            b, i = r
            if re.search(r"\.\s+[A-ZÀ-Ý]", b) and re.search(r"\.\s+[A-ZÀ-Ý]", i):
                for x, y in align_text([b], [i]):
                    yield "eml", x, "it", y, "", 0, group
            else:
                yield "eml", b, "it", i, "", 0, group


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
