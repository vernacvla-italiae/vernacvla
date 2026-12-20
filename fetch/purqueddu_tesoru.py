"""Antonio Purqueddu, De su tesoru de sa Sardigna / Del tesoro della Sardegna (Cagliari, 1779), the didactic poem
on silkworm breeding in Campidanese octaves of Cagliari, each octave with the Italian octave the author printed
facing it, and the author's notes to each canto in both languages, from the PDF with text of the edition by
Giuseppe Marci (Centro di Studi Filologici Sardi, Scrittori sardi, Cagliari, CUEC, 2004) on filologiasarda.eu.

    python fetch/purqueddu_tesoru.py <data> [--download]

The PDF prints the Campidanese on the even pages (octaves numbered) and the Italian on the odd ones (the same
octaves, unnumbered), then for each canto the Annotazioni, again Campidanese and Italian. The pages are read with
pdftotext -layout; running heads, page numbers, titles, the editor's footnotes (lines opening with a bare number
at the left margin, to the end of the page) and the note calls ("seda1", "(3)") are removed. Octaves run across
pages; each page is told Campidanese or Italian by its function words. Within a canto the octaves are paired in
order (the canto is used only if both sides have as many eight-line octaves), and each octave is cut into chunks
at the lines where both sides end a clause (. ; : ! ?), the lines of a chunk joined. The notes of cantos I and II
(the book does not print the Campidanese notes of canto III, and the note numbers of the Campidanese are lost in
the text layer) are aligned by sentences over the whole canto (Gale-Church, _align.py), and a bead is kept only if
it has at most two sentences a side, both sides share enough letter trigrams, their lengths differ by less
than a third and neither exceeds 500 characters (leading cross-references of the Italian, "V. canto II stanza
60.", are stripped). The closing canzone (settenari,
with side notes in the Italian) is left out. The translation is the author's own, in rhymed verse close to the
line: clean=0, group = purqueddu-<canto>-<octave> or purqueddu-<canto>-notes.
--download fetches the PDF and keeps its text gzipped in raw/.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

URL = "http://www.filologiasarda.eu/pubblicazioni/pdf/Purqueddu/03_de_su_tesoru.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "purqueddu-tesoru"
RAW = D / "raw" / "03_de_su_tesoru.txt.gz"
SRD_W = {"su", "sa", "is", "de", "chi", "e", "in", "po", "cun", "esti", "s'", "su", "sus", "custu", "no", "ddu"}
ITA_W = {"il", "la", "di", "che", "e", "in", "per", "con", "è", "del", "della", "non", "le", "gli", "si", "lo"}

if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "p.pdf")
        open(pdf, "wb").write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
        txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        f.write(txt)

pages = gzip.open(RAW, "rt", encoding="utf-8").read().split("\f")


def lang_of(lines):
    words = re.findall(r"[a-zà-ü']+", " ".join(lines).lower())
    s = sum(w in SRD_W - ITA_W for w in words) + sum(w.endswith(("us", "u")) for w in words) / 3
    i = sum(w in ITA_W - SRD_W for w in words) + sum(w.endswith(("o", "i")) for w in words) / 6
    return "srd" if s > i else "ita"


def body(page):
    """Lines of a page without running head, page number, titles and editor's footnotes."""
    out = []
    for ln in page.split("\n"):
        st = ln.strip()
        if re.match(r"^\d{1,2} \S", ln) and out:  # editor's footnote at the left margin: rest of page
            break
        if re.search(r"ANTONIO PURQUEDDU|De su tesoru de sa Sardigna", ln) or re.fullmatch(r"\d{1,3}", st) and \
                len(ln) - len(ln.lstrip()) < 8:
            continue
        out.append(ln.rstrip())
    return out


def clean(s):
    s = re.sub(r"\(\s*\d{0,2}\s*\)|\*+", " ", s)
    s = re.sub(r"(?<=[a-zà-ü’'.,;:!?»])\d{1,2}\b", "", s)  # note calls glued to a word
    s = s.replace("’", "'")
    return re.sub(r"\s+", " ", s).strip(" *")


def is_title(st):
    letters = [c for c in st if c.isalpha()]
    return letters and all(c.isupper() for c in letters)


rows = []
state = {"srd": ["front", 0], "ita": ["front", 0]}  # per language: section, canto
verse = {}   # canto -> {"srd": [stanzas], "ita": [stanzas]}; canto 4 = the canzone after canto III
notes = {}   # (canto, lang) -> lines
NUM = {"PRIMU": 1, "PRIMO": 1, "SEGUNDU": 2, "SECONDO": 2, "TERZU": 3, "TERZO": 3}
for page in pages:
    lines = body(page)
    text = [l for l in lines if l.strip() and not is_title(l.strip())]
    lang = lang_of(text) if text else "srd"
    for l in lines:
        st = l.strip()
        m = re.match(r"^(CANTU|CANTO) (\w+)$", st)
        if m and m.group(2) in NUM:
            for x in state.values():
                x[:] = ["verse", NUM[m.group(2)]]
            continue
        if st.startswith("ANNOTAZIONI"):
            state[lang][0] = "notes"
            continue
        if re.match(r"(?i)^fin[ei] d", st):
            sec, c = state[lang]
            state[lang][:] = ["verse", 4] if c == 3 and sec == "verse" else ["notes", c]
            continue
        if not st or is_title(st):
            continue
        sec, c = state[lang]
        if sec == "notes":
            notes.setdefault((c, lang), []).append(st)
        elif sec == "verse":
            v = verse.setdefault(c, {"srd": [], "ita": []})[lang]
            size = 8 if c < 4 else 6
            if lang == "srd" and c < 4:
                if re.fullmatch(r"\d{1,3}", st):
                    v.append([])
                elif v:
                    v[-1].append(clean(st))
            else:
                if not v or len(v[-1]) == size:
                    v.append([])
                v[-1].append(clean(re.sub(r"\s+str\. \d+$", "", st)))

FINAL = re.compile(r"[.;:!?][»”)\"']*$")
for canto, v in sorted(verse.items()):
    size = 8 if canto < 4 else 6
    so_all, io_all = v["srd"], v["ita"]
    print(f"canto {canto}: {len(so_all)} srd, {len(io_all)} ita stanzas", file=sys.stderr)
    if len(so_all) != len(io_all) or any(len(o) != size for o in so_all + io_all):
        print(f"  canto {canto} skipped", file=sys.stderr)
        continue
    for k, (so, io) in enumerate(zip(so_all, io_all), 1):
        a = 0
        for j in range(size):
            if j == size - 1 or FINAL.search(so[j]) and FINAL.search(io[j]):
                rows.append(("srd", " ".join(so[a:j + 1]), "it", " ".join(io[a:j + 1]), "", 0,
                             f"purqueddu-{canto}-{k}"))
                a = j + 1


def tri(x):
    x = re.sub(r"[^a-zà-ü]", "", x.lower())
    return {x[i:i + 3] for i in range(len(x) - 2)}


def prose(ls):
    t = "\n".join(ls)
    t = re.sub(r"\(\s*\)\.*|^\(\d{1,2}\)\s*", " ", t, flags=re.M)
    return clean(re.sub(r"(\w)-\n(\w)", r"\1\2", t).replace("\n", " "))


XREF = re.compile(r"^(?:I{1,3} ann\. \d+\.|V\. canto [IVX]+,? stanza \d+\.|Vedi il filugello alla parola [^.]+\.)\s*")
for (canto, lang), ls in sorted(notes.items()):
    if lang != "srd" or (canto, "ita") not in notes:
        continue
    for xa, xb, cost in gale_church(sentences(prose(ls)), sentences(prose(notes[(canto, "ita")]))):
        a, b = " ".join(xa), XREF.sub("", " ".join(xb))
        A, B = tri(a), tri(b)
        # a bead of notes is kept only if both sides are about as long (a third of them are shifted,
        # cut or merged with the next note, as the Italian canzonetta quoted in note 28 of canto II)
        if not b or not 0.75 <= len(a) / len(b) <= 1.33 or max(len(a), len(b)) > 500:
            continue
        if a and b and len(xa) <= 2 and len(xb) <= 2 and len(A & B) / max(1, min(len(A), len(B))) >= 0.25:
            rows.append(("srd", a, "it", b, "", 0, f"purqueddu-{canto}-notes"))

write(D, rows)
