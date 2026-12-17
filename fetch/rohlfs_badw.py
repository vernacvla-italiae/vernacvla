"""Phrases of the dictionaries of Gerhard Rohlfs published by the Bayerische Akademie der
Wissenschaften (BAdW) in its Abhandlungen and distributed by the BAdW as PDF under CC BY: the
Vocabolario supplementare dei dialetti delle Tre Calabrie (1966-67, with the Greek of Bova) and the
Vocabolario dei dialetti salentini (1956-61), from the ABBYY text layer of the PDFs.

    python fetch/rohlfs_badw.py <data> [calabrie|salentini] [--download]

Every dialect form is followed by the siglum of its place in parentheses, and then by its Italian
rendering ("si non chiuvia iva (R me) se non piovesse ci andrei; èra jutu ... (R me) ci sarei
andato ..."), so the siglum is the boundary between the two sides. A dialect phrase starts after the
last ":", ";", "||" or "," before its siglum, and its Italian ends at the next ";", "[" or at the
start of the next phrase; a "-" stands for the headword. Only phrases of 2 words or more are kept
(single words are the lexicon), and Italian renderings that open with a grammatical tag ("m.",
"f.", "ag.") are glosses of a single word and are left out. The letter of the siglum gives the
variety: in the Calabrian volumes B is the Greek of Bova (grk), C, M and R the provinces of
Cosenza, Catanzaro and Reggio (cal), L and P Lucania (left out); in the Salentine volumes L, B and
T are the provinces of Lecce, Brindisi and Taranto. The OCR has errors: phrases with damage that
cannot be mapped back and renderings that are descriptions are left out (ocr_check), clean=0.
"""
import gzip, os, re, subprocess, sys, tempfile, time, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
VOLUMES = {
    "calabrie": ("calabrese/rohlfs-calabrie", ["003762955", "003762957"]),
    "salentini": ("salentino/rohlfs-vds", ["000915996", "006209134", "000916000"]),
}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
WHICH = args[1:] or list(VOLUMES)

POS = re.compile(r"(?:m|f|n|a|ag|av|avv|pl|pi|sg|onm|loc|geogr|ctr|int|inter|imp|impf|pron|prep|cong|"
                 r"rifl|tr|intr|part|agg|esci|escl|dim|accr|pegg|gerg|fig|nome|soprann|sost)\.")
SIG_ITEM = r"[\w\-—]{1,7}"
SIG_GROUP = rf"(?:CMR|[A-Z][a-z]?)\s?{SIG_ITEM}(?:\s?,\s?{SIG_ITEM})*"
SIG = re.compile(rf"\(\s?({SIG_GROUP}(?:\s+{SIG_GROUP})*)\s?\)")
DSEP = re.compile(r"\|\||(?<=\s)[Il|]{1,2}(?=\s)|[:;,\]]|\bp\. es\.|\b(?:v|cfr|anche|ma|o)\.?\s(?=\S+\s\()")
WORD = re.compile(r"[^\W\d_]+", re.U)


def download(folder, ids):
    raw = os.path.join(DATA, folder, "raw")
    os.makedirs(raw, exist_ok=True)
    for i in ids:
        out = os.path.join(raw, i + ".txt.gz")
        if os.path.exists(out):                          # resumable: done volumes are skipped
            continue
        with tempfile.TemporaryDirectory() as tmp:
            pdf = os.path.join(tmp, "v.pdf")
            req = urllib.request.Request(f"https://publikationen.badw.de/de/{i}/{i}.pdf",
                                         headers={"User-Agent": UA})
            with urllib.request.urlopen(req) as r, open(pdf, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            txt = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, check=True).stdout
        with gzip.open(out + ".part", "wb") as f:
            f.write(txt)
        os.replace(out + ".part", out)
        time.sleep(1)


OCR_FIX = str.maketrans("аеорсхуіАВЕКМНОРСТХäëïöüÄÖÜ", "aeopcxyiABEKMHOPCTXàèìòùÀÒÙ")


def lines(path):
    """The lines of a volume, with the words cut at the end of a line joined again."""
    out = []
    for l in gzip.open(path, "rt", encoding="utf-8", errors="replace"):
        l = " ".join(l.replace("\f", " ").translate(OCR_FIX).split())
        if out and re.search(r"\w[­-]$", out[-1]) and l[:1].islower():
            out[-1] = out[-1][:-1] + l
        elif l:
            out.append(l)
    return out


HEAD = re.compile(r"^([•®©«»]\s*|[89o]\s+)?([^\W\d_][\w'’]*)\s(?=:|\(|\|\||I\s|v\.)")
# Taranto (T): the sources of the city, of Martina Franca, Mottola and Massafra (all but n. 15,
# Manduria) and the places of the north-west of the province are Apulian (apu), the rest Salentine
# Lecce (L): the villages where Griko is spoken and the sources on Griko
L_GRK_PLACES = set("cl co cs ma mp sl st z mt".split())
L_GRK_SOURCES = set("15 48 49 51 52 54 55 56 60".split())
T_APU = set("1 2 3 4 5 6 7 8 9 10 11 12 13 14 16 17 18 19 20 21 t mf mo ms p P st cr mt g".split())


def entries(ls):
    """(headword, marked as Greek by a bullet, text) of each entry."""
    head, greek, body = None, False, []
    for l in ls:
        m = HEAD.match(l)
        if m and (not body or re.search(r"[.,\]?!)]$", body[-1])):
            if head:
                yield head, greek, " ".join(body)
            head, greek, body = m.group(2), bool(m.group(1)), [l[m.end(2):]]
        elif head:
            body.append(l)
    if head:
        yield head, greek, " ".join(body)


def lang_of(sig, volume, greek):
    groups = re.findall(r"(CMR|[A-Z][a-z]?)\s?([^A-Z]*)", sig)
    letters = {g for g, _ in groups}
    if volume == "calabrie":
        if letters == {"B"}:
            return "grk"
        if letters and letters <= {"C", "M", "R", "CMR"}:
            return "cal"
        return None
    if not letters or not letters <= {"L", "B", "T"}:
        return None
    places = [(g, p.split("-")[0]) for g, ps in groups for p in re.split(r"[\s,]+", ps.strip()) if p]
    if not places:
        return None
    gr_village = all(g == "L" and p in L_GRK_PLACES for g, p in places)
    gr_source = all(g == "L" and p in L_GRK_SOURCES for g, p in places)
    if greek:                                   # the bullet marks the Greek words of the Lecce area
        return "grk" if all(g == "L" and p in L_GRK_PLACES | L_GRK_SOURCES for g, p in places) else None
    if gr_source:
        return "grk"
    if gr_village or any(g == "L" and p in L_GRK_PLACES | L_GRK_SOURCES for g, p in places):
        return None                             # Greek or Romance of the Greek villages: unclear
    langs = {"apu" if g == "T" and p in T_APU else "sal" for g, p in places}
    return langs.pop() if len(langs) == 1 else None


def latin(s):
    return all(not c.isalpha() or "LATIN" in unicodedata.name(c, "") for c in s)


def clean_dial(s, head):
    s = re.sub(r"(?<!\S)[-—–](?!\S)", head, s)
    s = re.sub(r"(\w)' (?=\w)", r"\1'", s.replace("’", "'")).strip(" .,;:!|")
    if re.search(r"[\d()\[\]=<>{}*\"«»_/\\|■]|\b(?:v|cfr|id|gr|lat)\.", s) or not latin(s):
        return None
    if not (2 <= len(WORD.findall(s)) <= 20) or not s[:1].islower() or "." in s:
        return None
    return s


def clean_it(s):
    s = s.split("[")[0]
    s = re.split(r"(?:^|[;.,]\s*|\s)v\.\s", s)[0]
    s = s.replace("’", "'").replace("‘", "'").strip(" .,;:")
    s = re.sub(r"^(?:si legga|anche|cioè)\s+", "", s)
    s = re.sub(r"\behe\b", "che", s)
    if not latin(s) or re.search(r"[\\■]|\brfl\.", s):
        return None
    if not s or s[0].isupper() or POS.match(s) or re.match(r"\w{1,3}\.(?:\s|$)", s) or re.match(r"(?:[A-Z]{1,3}|id|ib|cfr|lo stesso|come sopra)\b", s):
        return None
    if re.search(r"[\d()\[\]=<>{}*\"«»_/|]|\b(?:ctr|geogr|prov|comune|frazione|contrada)\b", s):
        return None
    if re.search(r"(?<!\S)[A-Z](?!\S)|(?<!\S)[b-df-hj-np-tv-z]{2,}(?!\S)", s):
        return None                                      # OCR junk: "ci sono G ca congz"
    return s if 1 <= len(WORD.findall(s)) <= 25 else None


# OCR damage that cannot be mapped back: "à"/"ò" read as "d"/"b" next to consonants or at the end
# of a word ("mdnciu", "pbzzanu", "dggiu", "serd"), Greek chi and theta read as "%" and "&" ("i%e",
# "me&èmu"), stray capitals and single consonants ("pelVamore", "terra ranazza f"), and in the
# Romance varieties the schwa or a final vowel read as "s" ("cambs vets"), "c" read as "e" and "à"
# as "d" after a vowel ("nee", "chidngana").
OCR_BAD = re.compile(r"(?<=[bcdfghlmnpqrstvzj])[db](?=[bcfghlmnpqstvz])|(?<=[bcfghmpqrstvzj])d(?=r)"
                     r"|(?<=[cfghjkmpqtvw])[db]|\b[db][cfgkmnpqstvz]|(?<=[^\W\d_]{2})[db]\b(?!')"
                     r"|(?<!\S)[b-dfghj-np-tv-z](?!\S|')|[^\W\d_A-Z][A-Z]|qud\b|db|bd|lh|[%&?—–]|[^\w\s'-]")
ROMANCE_BAD = re.compile(r"[^\W\d_]s\b(?!')|\bn?e[ei]\b|[aeiouàèìòù]d[nmcgpfvqk]")  # "nee" for "nce"
DESCR = re.compile(r"(?:si dice|dett[aeio] (?:di|da|dai|dall\w*|quando)|versi|formula|voce|esclamazione|"
                   r"espressione)\b")


def ocr_check(lang, d, it):
    """The pair with the tags of the rendering stripped, or (None, None) if either side is OCR junk
    or the rendering is a description rather than a translation."""
    it = re.sub(r"^(?:imprec|imper|congz?|onom|escl|pl)[.-]\s*", "", it).strip(" -")
    it = re.sub(r"\btè\b", "te", re.sub(r"\balia\b", "alla", it))
    it = re.split(r"\.\s", it)[0]                       # "... vendemmia. cruffu Vento'"
    if lang != "grk":
        d = re.sub(r"\balia\b", "alla", d)
    if OCR_BAD.search(d) or DESCR.match(it) or re.search(r"[^\W\d_A-Z][A-Z]|(?<!\w)'\w|[^\w\s',!?-]", it):
        return None, None
    if lang != "grk" and ROMANCE_BAD.search(d):
        return None, None
    return d, it


def pairs(volume, path):
    for head, greek, text in entries(lines(path)):
        text = re.sub(r"\s+([,;:])", r"\1", text)
        ms = list(SIG.finditer(text))
        for k, m in enumerate(ms):
            lang = lang_of(m.group(1), volume, greek)
            if not lang:
                continue
            before = text[ms[k - 1].end() if k else 0:m.start()]
            seps = list(DSEP.finditer(before))
            if k and not seps:                            # no boundary with the previous rendering
                continue
            dial = before[seps[-1].end():] if seps else before
            after = text[m.end():ms[k + 1].start() if k + 1 < len(ms) else len(text)]
            if k + 1 < len(ms):                           # the next phrase starts after the last ";"
                cut = max(after.rfind(";"), after.rfind(":"))
                if cut < 0:
                    cut = after.rfind(",")
                after = after[:cut] if cut >= 0 else ""
            after = after.split(";")[0]
            d, it = clean_dial(dial, head), clean_it(after)
            if d and it:
                d, it = ocr_check(lang, d, it)
            if d and it and d.lower() != it.lower():
                yield lang, d, it, m.group(1)


def main():
    for name in WHICH:
        folder, ids = VOLUMES[name]
        if "--download" in sys.argv:
            download(folder, ids)
        rows = []
        for i in ids:
            path = os.path.join(DATA, folder, "raw", i + ".txt.gz")
            if not os.path.exists(path):
                print("missing", path, "(run with --download)", file=sys.stderr)
                continue
            for lang, d, it, sig in pairs(name, path):
                rows.append((lang, d, "it", it, "", 0, f"{i}:{sig}"))
        write(os.path.join(DATA, folder), rows)


if __name__ == "__main__":
    main()
