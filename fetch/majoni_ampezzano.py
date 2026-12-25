"""Words and locutions of Ampezzan Ladin with their Italian, from Angelo Majoni, Cortina d'Ampezzo nella sua parlata.
Vocabolario ampezzano (Forlì, Valbonesi, 1929; reprint 1981 with additions), in the typed PDF of the Istitut Ladin
"Cesa de Jan" (2013, 100 pages, about 2,500 entries).

    python fetch/majoni_ampezzano.py <data> [--download]

--download fetches the PDF into raw/ (gzipped); the text is read with pdftotext (reading order, which keeps the two
columns apart). An entry starts on a line with a headword, a dot and a part of speech ("zùca. f. : zucca ; testa.
- pelàda : calvo."), or with a headword and a locution ("abàdo, dài - : prestar attenzione"); the other lines
continue the entry before them. Two kinds of pairs, group = kind:headword:
  (i)  head: the headword (the first of its variants) with the first item of its Italian sense, up to ";", "." or
       "(", when it has at most 4 words (longer senses are descriptions, not equivalents);
  (ii) loc: each locution of the entry written with the dash that stands for the headword ("- pelàda : calvo",
       "rèsta de - : treccia di aglio"), with the dash replaced by the headword, and its Italian up to ";", "." or
       "("; locutions and senses longer than 8 words are left out.
lang lld_misc (Ampezzan), clean=0.
"""
import gzip, re, subprocess, sys, tempfile, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://istitutoladino.opencontent.it/content/download/13409/50167/file/vocabolariomajoni.pdf"
W = r"[^\W\d_][\w'’àèéìíòóùú]*"
POS = r"(?:m|f|ag|av|v|inter|pron|prep|cong|indecl|n|num|art)\."
HEAD = re.compile(rf"^(?P<hw>{W}(?: (?:de|da) {W})?)(?: o [^.:]{{1,20}})?\s*\.\s*(?P<pos>{POS}(?:\s*(?:e [mf]|pl|inv|inf|sing)\.)*)\s*:\s*(?P<rest>.*)$")
LOCHEAD = re.compile(rf"^(?P<hw>{W}),\s*(?P<loc>[^:.]*?\s[-–]|[-–]\s[^:.]*?|[^:.]*?\s[-–]\s[^:.]*?)\s*\.?\s*:\s*(?P<rest>.*)$")
DASH = re.compile(r"(?:(?<=\s)|^)[-–](?=\s|$|[,!?])")
ABBR = re.compile(r"\b(?:Vd|cfr|sin|ted|spec|d|p|pl|av|ag|v|tr|inf|A\. A|fr|ca|ecc)\.\s*$")


def entries(lines):
    cur = None
    for line in lines:
        line = line.strip()
        if not line or re.fullmatch(r"[A-Z]", line):
            continue
        m = HEAD.match(line) or LOCHEAD.match(line)
        if m:
            if cur:
                yield cur
            cur = [m, line]
        elif cur:
            cur[1] += " " + line
    if cur:
        yield cur


def first_sense(s):
    """The first item of a sense; "" when it stops at an abbreviation that cuts it ("assicella grossa ca. 2 cm")."""
    s = " ".join(re.split(r"[;.(=]", s, maxsplit=1)[0].replace("’", "'").split()).strip(" ,:!?")
    last = s.rsplit(" ", 1)[-1].lower()
    if last in ("spec", "ecc", "sim"):
        return s.rsplit(" ", 1)[0].strip(" ,") if " " in s else ""
    return "" if last in ("ca", "d", "p", "cfr", "vd", "sin", "ted", "tr", "fr", "inf", "pl") else s


def short(s, n):
    return 0 < len(s.split()) <= n and not re.search(r"\d|\bd\b|\bVd\b|\bA\. ?A\b", s)


def pairs(text):
    text = text.replace("‘", "'").replace("’", "'")
    for m, full in entries(text.splitlines()):
        hw = m.group("hw")
        rest = full[m.start("rest"):]
        if m.groupdict().get("loc"):
            loc = " ".join(DASH.sub(hw, m.group("loc")).split())
            it = first_sense(rest)
            if short(loc, 8) and short(it, 8):
                yield "lld_misc", loc, "it", it, "", 0, f"loc:{hw}"
        else:
            it = first_sense(rest)
            if short(it, 4) and it.lower() != hw.lower():
                yield "lld_misc", hw, "it", it, "", 0, f"head:{hw}"
        # locutions with the dash for the headword, inside the entry: "...; - pelàda : calvo."
        for seg in re.finditer(r"(?:^|[.;:!?]\s)\s*([^.;:!?]*?)\s*:\s*([^.;:(=]+)", rest):
            loc, it = seg.group(1), seg.group(2)
            if not DASH.search(loc) or ABBR.search(loc + "."):
                continue
            loc = " ".join(DASH.sub(hw, loc).split()).strip(" ,")
            loc = re.sub(r"^(?:nella fr\.|A\. A\.)\s*", "", loc)
            it = " ".join(it.replace("’", "'").split()).strip(" ,")
            if short(loc, 8) and short(it, 8) and loc.lower() != hw.lower():
                yield "lld_misc", loc, "it", it, "", 0, f"loc:{hw}"


def main():
    out = data_dir() / "ladino" / "majoni-ampezzano"
    raw = out / "raw" / "vocabolariomajoni.pdf.gz"
    if "--download" in sys.argv or not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(gzip.decompress(raw.read_bytes()))
        f.flush()
        text = subprocess.run(["pdftotext", f.name, "-"], capture_output=True, text=True, check=True).stdout
    write(out, pairs(text))


if __name__ == "__main__":
    main()
