"""Proverbs and sayings of the Salento with their Italian translation from the posts of the Fondazione
Terra d'Otranto (fondazioneterradotranto.it), mostly the series "Dialetti salentini" and the proverb
collections of Armando Polito and other contributors (Nardò, Lecce and the rest of the province).

    python fetch/terradotranto.py <data> [--download]

--download fetches every post through the WordPress REST API (100 a request, one request a second;
robots.txt allows everything) into raw/posts-NNN.json.gz; it is resumable (pages already there are
skipped). The pairs are taken from two layouts. First, the numbered lists of the proverb posts:

    <p>12 <strong>DIALECT TEXT (often in capitals, "/" marks the rhyme)</strong></p>
    <p><em>Italian translation</em> (a word of explanation in brackets)</p>

The dialect line is lower-cased when it is all in capitals, notes [n] and brackets inside the Italian
(and stray ones) are dropped, and a pair is kept only if the paragraph after the bold one is wholly italic (group
<post>.<n>). Second, the phrases quoted in the prose of every post, in italics and followed by their
Italian in brackets ("<em>Mangia fae ca ti 'ntòstanu l'osse!</em> (Mangia fave che ti si induriscono le
ossa!)"; group <post>): since the same layout serves Latin, titles and Italian glosses, the italic side
must look Salentine (a share of words in -u, of initial double consonants, of ddh/ddr and of function
words such as lu, ti, cu, nnu, cchiù of at least 0.35, and at most one Latin function word) and the
bracket side Italian (under 15% of words in -u); the explanation after "cioè", "=" or ", ossia" is cut,
a comment after ";" is cut, and a bracket with "/" is dropped unless the italic side has one too. Also dropped: brackets
with digits, "n.d.a", "cm.", "pp." or starting with "ovvero", italic sides without a Salentine marker (a word in -u,
ddh/ddr, 'nc, ti, lu, cu, ca...) or with letters foreign to it, and pairs with almost no letter trigrams in common
(under 0.05) whose lengths differ by more than a factor 2. Single words are left out.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://www.fondazioneterradotranto.it/wp-json/wp/v2/posts?per_page=100&page={}&_fields=id,link,title,content"


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    page = 1
    while True:
        f = raw / f"posts-{page:03d}.json.gz"
        if not f.exists():
            req = urllib.request.Request(API.format(page), headers=UA)
            try:
                body = urllib.request.urlopen(req, timeout=120).read()
            except urllib.error.HTTPError as e:
                if e.code == 400:  # past the last page
                    break
                raise
            if not json.loads(body):
                break
            f.write_bytes(gzip.compress(body))
            time.sleep(1)
        page += 1


def text(s):
    s = re.sub(r"<[^>]+>", "", s)
    return " ".join(html.unescape(s).replace("\xa0", " ").split())


def dial(s):
    s = re.sub(r"\[\d+\]", "", text(s))
    s = re.sub(r"\s*/\s*", " / ", s).strip(" .;:,").strip()
    letters = [c for c in s if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        s = s.lower()
        s = s[:1].upper() + s[1:]
    return s


def ital(s):
    s = re.sub(r"\[\d+\]", "", text(s))
    s = re.sub(r"\s*\([^()]*\)", "", s)
    s = re.sub(r"\s*[()]\s*", " ", s)                   # a bracket left open or closed
    return " ".join(s.split()).strip(" .;:,").strip()


PARA = re.compile(r"(?s)<p[^>]*>(.*?)</p>")
NUM = re.compile(r"(?s)^\s*(\d{1,4})\s*[.)]?\s*((?:<[^>]+>|[‘’'\s])*<strong>.*)$")
ITAL = re.compile(r"(?s)^\s*(?:<em>.*?</em>[\s(),.;:a-zàèéìòù’'\d\-]*)+$", re.I)


LAT = re.compile(r"(?i)\b(et|est|in|ad|cum|de|sunt|quae|qui|quod|non|ut|per)\b")
FW = set("lu li ti cu nu nnu ci ete nc nci cce quandu sulu ca pi cchiù cchiui nienzi addhu iddhu iddha".split())
INLINE = re.compile(r"<em>([^<]{6,250})</em>\s*\(\s*(?:=\s*)?([^()<]{6,250})\)")


def salentine(s):
    words = [w.strip("’'‘") for w in re.findall(r"[a-zàèéìòù’'‘]+", s.lower())]
    words = [w for w in words if w]
    if len(words) < 2:
        return False
    u = sum(w.endswith("u") for w in words)
    dbl = sum(bool(re.match(r"(cc|ss|mm|pp|bb|ll|tt|nn|ff|gg|rr|zz|vv|dd)[aeiouàèìòù]", w)) for w in words)
    ddh = 3 * bool(re.search(r"dd[hr]", s.lower()))
    fw = sum(w in FW for w in words)
    return u >= 1 and len(LAT.findall(s)) <= 1 and (u + dbl + ddh + fw) / len(words) >= 0.35


def italian(s):
    words = re.findall(r"[a-zàèéìòù]+", s.lower())
    return bool(words) and sum(w.endswith("u") for w in words) / len(words) < 0.15


def tri(s):
    s = " " + re.sub(r"[^a-z]+", " ", s.lower().translate(str.maketrans("àáâèéêìíîòóôùúû", "aaaeeeiiiooouuu"))) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def overlap(a, b):
    A, B = tri(a), tri(b)
    return len(A & B) / max(1, len(A | B))


MARK = re.compile(r"(?i)(?:\w{2,}u\b|dd[hr]|['‘’]nc|\b(?:ti|te|lu|li|cu|nnu|nna|nc|nci|ca|cce|cchiù|cchiui)\b)")
FOREIGN = re.compile(r"(?i)sh|zh|ph|w|k|y|[<>()\d]")
NOTE = re.compile(r"(?i)n\.\s?d\.\s?a|\bcm\.|\bpp\.|\d|^ovvero\b")


def inline(post):
    for m in INLINE.finditer(post["content"]["rendered"]):
        d = dial(m.group(1)).strip("“”\"")
        i = re.split(r"\s*(?:,?\s*cioè\b|=|,\s*ossia\b)", text(m.group(2)))[0]
        if ";" in i and ";" not in d:
            i = i.split(";")[0]                     # a comment after the translation
        i = re.sub(r"\s*\[[^\]]*\]", "", i).replace(")", "").strip(" .;:,“”\"").strip()
        if "/" in i and "/" not in d:
            continue
        if NOTE.search(i) or FOREIGN.search(d) or not MARK.search(d):
            continue                                # notes, references, Latin, Italian or other languages
        if overlap(d, i) < 0.05 and max(len(d), len(i)) > 2 * min(len(d), len(i)):
            continue                                # an explanation or something else, not a translation
        if salentine(d) and italian(i):
            yield d, i


def pairs(post):
    paras = PARA.findall(post["content"]["rendered"])
    paras = [p for p in paras if text(p)]
    for a, b in zip(paras, paras[1:]):
        m = NUM.match(a)
        if not m or not ITAL.match(b):
            continue
        body = m.group(2)
        if re.sub(r"(?s)<strong>.*?</strong>|<[^>]+>|\[\d+\]|[\s‘’']", "", body):
            continue  # the paragraph is not just the bold dialect text
        d, i = dial(body), ital(b)
        if len(d.split()) < 2 or not i:
            continue
        yield m.group(1), d, i


if __name__ == "__main__":
    data = data_dir()
    out = data / "salentino" / "terradotranto"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for f in sorted(raw.glob("posts-*.json.gz")):
        for post in json.loads(gzip.decompress(f.read_bytes())):
            for n, d, i in pairs(post):
                rows.append(("sal", d, "it", i, "", 0, f"{post['id']}.{n}"))
            for d, i in inline(post):
                rows.append(("sal", d, "it", i, "", 0, str(post["id"])))
    write(out, rows)
